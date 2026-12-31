"""CANOG Gestão: API foundation. Not yet production-ready."""
import os, uuid, hashlib, hmac, secrets, io, calendar, re, base64, mimetypes, pathlib, json
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timedelta, timezone, date
from typing import Optional, Literal
import jwt
from fastapi import Request, FastAPI, Depends, HTTPException, Header, UploadFile, File, Form, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, BeforeValidator
from typing import Annotated
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import logging
from sqlalchemy import create_engine, String, Integer, ForeignKey, DateTime, Numeric, Boolean, select, UniqueConstraint, Text, func, text, inspect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session

DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./canog_dev.db')
if DATABASE_URL.startswith('postgres://'): DATABASE_URL='postgresql://'+DATABASE_URL[11:]
engine=create_engine(DATABASE_URL, connect_args={'check_same_thread':False} if DATABASE_URL.startswith('sqlite') else {}, pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine)
SECRET=os.getenv('JWT_SECRET','')
app=FastAPI(title='CANOG Gestão API',version='0.18.0')
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in os.getenv('CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(',') if x.strip()],allow_methods=['GET','POST','PATCH','PUT'],allow_headers=['Authorization','Content-Type'])
class Base(DeclarativeBase): pass
class Tenant(Base):
 __tablename__='tenants'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 name:Mapped[str]=mapped_column(String(160))
class User(Base):
 __tablename__='users'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 email:Mapped[str]=mapped_column(String(200),unique=True)
 password_hash:Mapped[str]=mapped_column(String(250))
 role:Mapped[str]=mapped_column(String(30),default='admin')
class StaffAccess(Base):
 __tablename__='staff_access'
 user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
 name:Mapped[str]=mapped_column(String(160))
 enabled:Mapped[bool]=mapped_column(Boolean,default=True)
 permissions:Mapped[str]=mapped_column(Text,default='[]')
 revision:Mapped[int]=mapped_column(Integer,default=0)

MODULES={'pdv','simulator','customers','inventory','contracts','retail','maintenance','finance','collections','documents','dashboard','reports'}
OPERATIONS_READ={'retail','maintenance','dashboard','finance','reports'}
CONSOLIDATED_OPERATIONS={'dashboard','finance','reports'}

def normalize_permissions(values):
 # Existing employees with the old combined permission retain both modules.
 p=set(values)
 if 'operations' in p:
  p.remove('operations'); p.update(('retail','maintenance'))
 return p & MODULES

def permissions_for(u):
 return MODULES.copy() if u.role=='admin' else getattr(u,'_module_permissions',set())

def staff_route(path,method,p):
 p=normalize_permissions(p)
 if path=='/auth/me': return method=='GET'
 if path.startswith('/pdv/'): return 'pdv' in p
 if path=='/simulate': return 'simulator' in p
 if path=='/customers': return bool(p & ({'customers','contracts','finance','collections','documents','maintenance'} if method=='GET' else {'customers'}))
 if path.startswith('/customers/'): return 'customers' in p
 if path.startswith('/devices/') and method in ('PATCH','DELETE'): return 'inventory' in p
 if path=='/devices': return bool(p & ({'inventory','contracts'} if method=='GET' else {'inventory'}))
 if path=='/device-sales/customers': return method=='GET' and 'inventory' in p
 if path=='/device-sales': return bool(p & {'inventory','finance','reports','dashboard'}) if method=='GET' else method=='POST' and 'inventory' in p
 if path.startswith('/device-sales/payments/') and method=='POST': return 'finance' in p
 if path.startswith('/device-sales/') and path.endswith('/refund') and method=='POST': return 'inventory' in p
 if path=='/contracts' and method=='GET': return bool(p & {'contracts','finance','collections','documents','dashboard'})
 if path.startswith('/contracts/') and path.endswith('/documents'): return 'documents' in p
 if path.startswith('/documents/'):
  if method=='GET' and path.endswith('/download'): return bool(p & {'documents','finance'})
  return 'documents' in p
 if path=='/contracts' or path.startswith('/contracts/'): return 'contracts' in p
 if path=='/installments' and method=='GET': return bool(p & {'finance','collections','contracts','dashboard'})
 if path.startswith('/installments/'): return 'finance' in p
 if path.startswith('/collections/'): return 'collections' in p
 if path=='/operations/repair-devices' and method=='GET': return 'maintenance' in p
 if path=='/operations' and method=='GET': return bool(p & OPERATIONS_READ)
 if path=='/operations/products' or path.startswith('/operations/products/'): return 'retail' in p
 if path.startswith('/operations/orders/'):
  parts=path.split('/')
  if len(parts)>=5 and parts[4] in ('photos','pdf'): return 'maintenance' in p
  if len(parts)==4 and method=='POST': return parts[3]=='repair' and 'maintenance' in p
  if len(parts)==4 and method=='PUT': return 'maintenance' in p
  # The handler additionally checks the stored order kind before allowing an action.
  if len(parts)==5 and parts[4]=='action' and method=='POST': return bool(p & {'retail','maintenance'})
  if len(parts)==5 and parts[4]=='device' and method=='PATCH': return 'maintenance' in p
  return False
 if path=='/dashboard' or path.startswith('/dashboard/'): return 'dashboard' in p
 if path.startswith('/reports/'): return 'reports' in p
 if path=='/portal/access': return 'contracts' in p
 return False

class Customer(Base):
 __tablename__='customers'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 name:Mapped[str]=mapped_column(String(160))
 cpf:Mapped[str]=mapped_column(String(11))
 phone:Mapped[str]=mapped_column(String(30),default='')
 email:Mapped[str]=mapped_column(String(200),default='')
 address:Mapped[str]=mapped_column(String(500),default='')
 __table_args__=(UniqueConstraint('tenant_id','cpf'),)
class PersonRole(Base):
 __tablename__='person_roles'
 customer_id:Mapped[str]=mapped_column(ForeignKey('customers.id'),primary_key=True)
 classification:Mapped[str]=mapped_column(String(20))
class Device(Base):
 __tablename__='devices'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 model:Mapped[str]=mapped_column(String(120))
 imei:Mapped[str]=mapped_column(String(20))
 cost_cents:Mapped[int]=mapped_column(Integer)
 sale_price_cents:Mapped[Optional[int]]=mapped_column(Integer,nullable=True,default=None)
 color:Mapped[str]=mapped_column(String(60),default='')
 capacity:Mapped[str]=mapped_column(String(60),default='')
 serial_number:Mapped[Optional[str]]=mapped_column(String(120),nullable=True)
 battery_health:Mapped[Optional[int]]=mapped_column(Integer,nullable=True)
 status:Mapped[str]=mapped_column(String(25),default='available')
 __table_args__=(UniqueConstraint('tenant_id','imei'),)

class DirectSale(Base):
 __tablename__='direct_sales'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 device_id:Mapped[str]=mapped_column(String(36),index=True)
 device_name:Mapped[str]=mapped_column(String(300))
 customer_id:Mapped[Optional[str]]=mapped_column(String(36),nullable=True)
 buyer_name:Mapped[str]=mapped_column(String(160),default='')
 buyer_phone:Mapped[str]=mapped_column(String(30),default='')
 price_cents:Mapped[int]=mapped_column(Integer)
 cost_cents:Mapped[int]=mapped_column(Integer)
 status:Mapped[str]=mapped_column(String(20),default='completed')
 created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
 created_by:Mapped[str]=mapped_column(String(36))
 cancelled_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
 cancelled_by:Mapped[Optional[str]]=mapped_column(String(36),nullable=True)
 cancel_reason:Mapped[str]=mapped_column(String(500),default='')

class DirectSalePayment(Base):
 __tablename__='direct_sale_payments'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 sale_id:Mapped[str]=mapped_column(ForeignKey('direct_sales.id'),index=True)
 group_number:Mapped[int]=mapped_column(Integer)
 method:Mapped[str]=mapped_column(String(20))
 number:Mapped[int]=mapped_column(Integer)
 installments:Mapped[int]=mapped_column(Integer)
 amount_cents:Mapped[int]=mapped_column(Integer)
 due_at:Mapped[Optional[date]]=mapped_column(nullable=True)
 status:Mapped[str]=mapped_column(String(20))
 paid_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
 confirmed_by:Mapped[Optional[str]]=mapped_column(String(36),nullable=True)
 last_reversal_reason:Mapped[str]=mapped_column(String(500),default='')
 last_reversed_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
 __table_args__=(UniqueConstraint('sale_id','group_number','number'),)

class Contract(Base):
 __tablename__='contracts'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 customer_id:Mapped[str]=mapped_column(String(36))
 guarantor_id:Mapped[Optional[str]]=mapped_column(String(36),nullable=True)
 device_id:Mapped[str]=mapped_column(String(36))
 status:Mapped[str]=mapped_column(String(25),default='draft')
 documents_approved:Mapped[bool]=mapped_column(Boolean,default=False)
 installments_count:Mapped[int]=mapped_column(Integer,default=12)
 installment_cents:Mapped[int]=mapped_column(Integer,default=0)
 entry_cents:Mapped[int]=mapped_column(Integer,default=0)
 trade_in_cents:Mapped[int]=mapped_column(Integer,default=0)
 residual_cents:Mapped[int]=mapped_column(Integer,default=0)
 first_due:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
 signed_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
 delivered_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
class Installment(Base):
 __tablename__='installments'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 contract_id:Mapped[str]=mapped_column(String(36),index=True)
 number:Mapped[int]=mapped_column(Integer)
 amount_cents:Mapped[int]=mapped_column(Integer)
 due_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
 status:Mapped[str]=mapped_column(String(25),default='pending')
 paid_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
 confirmed_by:Mapped[Optional[str]]=mapped_column(String(36),nullable=True)
 proof_id:Mapped[Optional[str]]=mapped_column(String(36),nullable=True)
class CollectionEvent(Base):
 __tablename__='collection_events'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 customer_id:Mapped[str]=mapped_column(String(36),index=True)
 contract_id:Mapped[Optional[str]]=mapped_column(String(36),nullable=True)
 channel:Mapped[str]=mapped_column(String(25))
 outcome:Mapped[str]=mapped_column(String(40))
 notes:Mapped[str]=mapped_column(Text,default='')
 follow_up_date:Mapped[Optional[date]]=mapped_column(nullable=True)
 created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
 created_by:Mapped[str]=mapped_column(String(36))

class CollectionEventIn(BaseModel):
 customer_id:str
 contract_id:Optional[str]=None
 channel:str
 outcome:str
 notes:str=Field(default='',max_length=2000)
 follow_up_date:Optional[date]=None

class HistoricalSale(Base):
 __tablename__='historical_sales'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 sale_number:Mapped[str]=mapped_column(String(40))
 contract_id:Mapped[str]=mapped_column(String(36))
 __table_args__=(UniqueConstraint('tenant_id','sale_number'),)

class HistoricalReceipt(Base):
 __tablename__='historical_receipts'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 installment_id:Mapped[str]=mapped_column(String(36))
 amount_cents:Mapped[int]=mapped_column(Integer)
 excess_cents:Mapped[int]=mapped_column(Integer,default=0)
 paid_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True)
 __table_args__=(UniqueConstraint('tenant_id','installment_id'),)

def historical_finance(s,tenant_id):
 receipts=s.scalars(select(HistoricalReceipt).where(HistoricalReceipt.tenant_id==tenant_id)).all()
 return {r.installment_id:r for r in receipts}

class Audit(Base):
 __tablename__='audit_logs'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(String(36),index=True)
 actor_id:Mapped[str]=mapped_column(String(36))
 action:Mapped[str]=mapped_column(String(80))
 target_id:Mapped[str]=mapped_column(String(36))
 at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class Document(Base):
 __tablename__='documents'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 contract_id:Mapped[str]=mapped_column(String(36),index=True)
 kind:Mapped[str]=mapped_column(String(40))
 filename:Mapped[str]=mapped_column(String(200))
 path:Mapped[str]=mapped_column(String(500))
 mime:Mapped[str]=mapped_column(String(100))
 status:Mapped[str]=mapped_column(String(20),default='pending')
 uploaded_by:Mapped[str]=mapped_column(String(36))
 created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class PersonDocument(Base):
 __tablename__='person_documents'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 customer_id:Mapped[str]=mapped_column(ForeignKey('customers.id'),index=True)
 kind:Mapped[str]=mapped_column(String(40))
 filename:Mapped[str]=mapped_column(String(200))
 path:Mapped[str]=mapped_column(String(500))
 mime:Mapped[str]=mapped_column(String(100))
 created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
 __table_args__=(UniqueConstraint('customer_id','kind'),)
class ContractLegalDetails(Base):
 customer_instagram:Mapped[str]=mapped_column(String(120),default="")
 guarantor_instagram:Mapped[str]=mapped_column(String(120),default="")
 guarantor_marital_status:Mapped[str]=mapped_column(String(120),default="")
 device_condition:Mapped[str]=mapped_column(String(120),default="")
 entry_payment_method:Mapped[str]=mapped_column(String(120),default="")
 template_version:Mapped[int]=mapped_column(Integer,default=1)
 __tablename__='contract_legal_details'
 contract_id:Mapped[str]=mapped_column(String(36),primary_key=True)
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 customer_postal_code:Mapped[str]=mapped_column(String(20),default='')
 customer_marital_status:Mapped[str]=mapped_column(String(80),default='')
 customer_occupation:Mapped[str]=mapped_column(String(120),default='')
 guarantor_postal_code:Mapped[str]=mapped_column(String(20),default='')
 activation_fee_cents:Mapped[Optional[int]]=mapped_column(Integer,nullable=True)
 contract_end_date:Mapped[Optional[date]]=mapped_column(nullable=True)
 inspection_date:Mapped[Optional[date]]=mapped_column(nullable=True)
 contract_date:Mapped[Optional[date]]=mapped_column(nullable=True)

class LegalDetailsIn(BaseModel):
 customer_instagram:str=Field(default="",max_length=120)
 guarantor_instagram:str=Field(default="",max_length=120)
 guarantor_marital_status:str=Field(default="",max_length=120)
 device_condition:str=Field(default="",max_length=120)
 entry_payment_method:str=Field(default="",max_length=120)
 customer_postal_code:str=Field(default="",max_length=20)
 customer_marital_status:str=Field(default="",max_length=80)
 customer_occupation:str=Field(default="",max_length=120)
 guarantor_postal_code:str=Field(default="",max_length=20)
 activation_fee_cents:Optional[int]=Field(default=None,ge=0)
 contract_end_date:Optional[date]=None
 inspection_date:Optional[date]=None
 contract_date:Optional[date]=None

# Digital inspection of the rented device. A draft can be edited until signed.
class DeviceInspection(Base):
 __tablename__='device_inspections'
 contract_id:Mapped[str]=mapped_column(String(36),primary_key=True)
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 checks_json:Mapped[str]=mapped_column(Text)
 observations:Mapped[str]=mapped_column(Text,default='')
 accessories:Mapped[str]=mapped_column(String(500),default='')
 inspected_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
 inspector_id:Mapped[str]=mapped_column(String(36))

INSPECTION_FIELDS=('screen','touch','cameras','speakers','microphone','buttons','charging','wifi','bluetooth','face_id','battery','body','imei_verified')
class InspectionIn(BaseModel):
 checks:dict[str,str]
 observations:str=Field(default='',max_length=4000)
 accessories:str=Field(default='',max_length=500)

class StoreSettings(Base):
 __tablename__='store_settings'
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),primary_key=True)
 pix_key:Mapped[str]=mapped_column(String(200),default='')
 pix_name:Mapped[str]=mapped_column(String(200),default='')
 pix_qr_path:Mapped[str]=mapped_column(String(500),default='')
 partner_share_pct:Mapped[int]=mapped_column(Integer,default=20)
class PortalCredential(Base):
 __tablename__='portal_credentials'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 customer_id:Mapped[str]=mapped_column(String(36),index=True)
 password_hash:Mapped[str]=mapped_column(String(250))
 __table_args__=(UniqueConstraint('tenant_id','customer_id'),)
class Login(BaseModel): email:str; password:str
class CustomerIn(BaseModel): name:str=Field(min_length=2); cpf:str=Field(pattern=r'^\d{11}$'); phone:str=''; email:str=''; address:str=''; classification:Optional[str]=Field(default=None,pattern=r'^(client|guarantor|both)$')
def normalize_imei(value):
 return re.sub(r'\s+', '', value) if isinstance(value,str) else value

IMEI = Annotated[str, Field(pattern=r'^[0-9]{15}$'), BeforeValidator(normalize_imei)]

@app.exception_handler(RequestValidationError)
async def friendly_validation(request:Request, exc:RequestValidationError):
 messages=[]
 for error in exc.errors():
  field=str(error.get('loc', [''])[-1]); kind=error.get('type','')
  logging.getLogger('canog.validation').warning('Validação: %s %s %s',request.method,field,kind)
  label={'imei':'IMEI','cpf':'CPF','email':'e-mail','name':'nome','model':'modelo','password':'senha','cost_cents':'custo','sale_price_cents':'valor de venda','status':'status','first_due':'primeiro vencimento','file':'arquivo','serial_number':'número de série','battery_health':'saúde da bateria (0 a 100)'}.get(field)
  if field=='imei': msg='Informe um IMEI com 15 números.'
  elif field=='cpf': msg='Confira o CPF informado.'
  elif kind=='missing': msg=f'Preencha o campo {label}.' if label else 'Preencha os campos obrigatórios.'
  else: msg=f'Confira o campo {label}.' if label else 'Confira os dados informados e tente novamente.'
  if msg not in messages: messages.append(msg)
 return JSONResponse(status_code=422,content={'detail':' '.join(messages)})

DEVICE_MANUAL_STATUSES=('available','inactive','maintenance')

class DeviceMetadata(BaseModel):
 sale_price_cents:Optional[int]=Field(default=None,ge=0,le=2147483647,strict=True)
 serial_number:Optional[str]=Field(default=None,max_length=120)
 battery_health:Optional[int]=Field(default=None,ge=0,le=100,strict=True)

class DeviceIn(DeviceMetadata): model:str=Field(min_length=2); imei:IMEI; cost_cents:int=Field(ge=0); color:str=''; capacity:str=''; status:Literal['available','inactive','maintenance']='available'
class ContractIn(BaseModel): customer_id:str; guarantor_id:Optional[str]=None; device_id:str; installments_count:int=Field(ge=1,le=60); installment_cents:int=Field(ge=1); entry_cents:int=Field(default=0,ge=0); trade_in_cents:int=Field(default=0,ge=0); residual_cents:int=Field(default=0,ge=0); first_due:Optional[datetime]=None
class DocsIn(BaseModel): approved:bool

def db():
 with SessionLocal() as s: yield s

def pw_hash(password):
 salt=secrets.token_hex(16); digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000)
 return salt+':'+digest.hex()
def pw_verify(password,stored):
 try:
  salt,digest=stored.split(':'); candidate=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000)
  return hmac.compare_digest(candidate.hex(),digest)
 except (ValueError,TypeError): return False

def actor(request:Request,authorization:Optional[str]=Header(None),s:Session=Depends(db)):
 if not SECRET: raise HTTPException(503,'JWT_SECRET não configurado')
 if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Token ausente')
 try: payload=jwt.decode(authorization[7:],SECRET,algorithms=['HS256'],audience='admin')
 except jwt.PyJWTError: raise HTTPException(401,'Token inválido')
 u=s.get(User,payload.get('sub'))
 if not u or u.tenant_id!=payload.get('tenant'): raise HTTPException(401,'Usuário inválido')
 if u.role=='staff':
  access=s.get(StaffAccess,u.id)
  if not access or not access.enabled or payload.get('rev')!=access.revision: raise HTTPException(401,'Sessão encerrada')
  u._module_permissions=normalize_permissions(json.loads(access.permissions))
  if not staff_route(request.url.path,request.method,u._module_permissions): raise HTTPException(403,'Permissão insuficiente')
 elif u.role!='admin': raise HTTPException(403,'Perfil inválido')
 return u

def scoped(s,cls,identifier,u):
 item=s.scalar(select(cls).where(cls.id==identifier,cls.tenant_id==u.tenant_id))
 if not item: raise HTTPException(404,'Registro não encontrado')
 return item

def audit(s,u,action,target): s.add(Audit(tenant_id=u.tenant_id,actor_id=u.id,action=action,target_id=target))

def production_configuration_errors():
 if os.getenv('APP_ENV','development').lower()!='production': return []
 errors=[]
 if engine.dialect.name!='postgresql': errors.append('PostgreSQL obrigatório em produção')
 if len(SECRET)<32 or SECRET.startswith('COLOQUE_'): errors.append('JWT_SECRET forte obrigatório')
 if not all(os.getenv(k) for k in ('R2_BUCKET','R2_ENDPOINT','R2_ACCESS_KEY_ID','R2_SECRET_ACCESS_KEY')): errors.append('R2 obrigatório')
 origins=[x.strip() for x in os.getenv('CORS_ORIGINS','').split(',') if x.strip()]
 if not origins or '*' in origins or any(not x.startswith('https://') for x in origins): errors.append('CORS deve listar apenas origens HTTPS')
 return errors

def provision_store_owner():
 email=os.getenv('CANOG_OWNER_EMAIL','').strip().lower()
 password=os.getenv('CANOG_OWNER_PASSWORD','')
 if not email or not password: return
 technical_email=os.getenv('ADMIN_EMAIL','').strip().lower()
 if not technical_email or email==technical_email or email==os.getenv('CANOG_RESET_ADMIN_EMAIL','').strip().lower():
  raise RuntimeError('E-mail do proprietário deve ser diferente do administrador técnico')
 if len(password)<12 or len(password)>512 or '@' not in email or len(email)>200:
  raise RuntimeError('Credenciais do proprietário inválidas')
 with SessionLocal() as s:
  technical=s.scalar(select(User).where(User.email==technical_email,User.role=='admin'))
  if not technical: raise RuntimeError('Administrador técnico não encontrado')
  existing=s.scalar(select(User).where(User.email==email))
  if existing:
   if existing.tenant_id!=technical.tenant_id or existing.role!='admin':
    raise RuntimeError('Conta do proprietário conflita com usuário existente')
   return
  s.add(User(tenant_id=technical.tenant_id,email=email,password_hash=pw_hash(password),role='admin'))
  s.commit()

@app.on_event('startup')
def validate_production_startup():
 errors=production_configuration_errors()
 if errors: raise RuntimeError('Configuração insegura de produção: '+ '; '.join(errors))
 with engine.begin() as conn:
  if engine.dialect.name=='postgresql':
   conn.execute(text('ALTER TABLE devices ADD COLUMN IF NOT EXISTS serial_number VARCHAR(120)'))
   conn.execute(text('ALTER TABLE devices ADD COLUMN IF NOT EXISTS battery_health INTEGER'))
   conn.execute(text('ALTER TABLE devices ADD COLUMN IF NOT EXISTS sale_price_cents INTEGER'))
  else:
   columns={c['name'] for c in inspect(conn).get_columns('devices')}
   if 'serial_number' not in columns: conn.execute(text('ALTER TABLE devices ADD COLUMN serial_number VARCHAR(120)'))
   if 'battery_health' not in columns: conn.execute(text('ALTER TABLE devices ADD COLUMN battery_health INTEGER'))
   if 'sale_price_cents' not in columns: conn.execute(text('ALTER TABLE devices ADD COLUMN sale_price_cents INTEGER'))
 ContractLegalDetails.__table__.create(engine,checkfirst=True)
 with engine.begin() as conn:
  cols={c['name'] for c in inspect(conn).get_columns('contract_legal_details')}
  for key in ['customer_instagram', 'guarantor_instagram', 'guarantor_marital_status', 'device_condition', 'entry_payment_method']:
   if key not in cols: conn.execute(text(f"ALTER TABLE contract_legal_details ADD COLUMN {key} VARCHAR(120) DEFAULT '' NOT NULL"))
  if 'template_version' not in cols: conn.execute(text('ALTER TABLE contract_legal_details ADD COLUMN template_version INTEGER DEFAULT 1 NOT NULL'))
 PersonRole.__table__.create(engine,checkfirst=True)
 StaffAccess.__table__.create(engine,checkfirst=True)
 PersonDocument.__table__.create(engine,checkfirst=True)
 DirectSale.__table__.create(engine,checkfirst=True)
 DirectSalePayment.__table__.create(engine,checkfirst=True)
 provision_store_owner()

@app.get('/health')
def health(): return {'status':'ok','version':'0.18.0'}
@app.post('/auth/login')
def login(body:Login,s:Session=Depends(db)):
 if not SECRET: raise HTTPException(503,'JWT_SECRET não configurado')
 u=s.scalar(select(User).where(User.email==body.email.lower().strip()))
 if not u or not pw_verify(body.password,u.password_hash): raise HTTPException(401,'Credenciais inválidas')
 access=s.get(StaffAccess,u.id) if u.role=='staff' else None
 if u.role=='staff' and (not access or not access.enabled): raise HTTPException(401,'Credenciais inválidas')
 token=jwt.encode({'rev':access.revision if access else 0,'sub':u.id,'tenant':u.tenant_id,'aud':'admin','exp':datetime.now(timezone.utc)+timedelta(hours=8)},SECRET,algorithm='HS256')
 return {'access_token':token,'token_type':'bearer','role':u.role}
@app.get('/collections/history')
def collection_history(customer_id:Optional[str]=None,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 q=select(CollectionEvent).where(CollectionEvent.tenant_id==u.tenant_id)
 if customer_id:
  scoped(s,Customer,customer_id,u)
  q=q.where(CollectionEvent.customer_id==customer_id)
 rows=s.scalars(q.order_by(CollectionEvent.created_at.desc(),CollectionEvent.id.desc())).all()
 return [{'id':r.id,'customer_id':r.customer_id,'contract_id':r.contract_id,'channel':r.channel,'outcome':r.outcome,'notes':r.notes,'follow_up_date':r.follow_up_date.isoformat() if r.follow_up_date else None,'created_at':r.created_at.isoformat(),'created_by':r.created_by} for r in rows]

@app.post('/collections/history',status_code=201)
def add_collection_history(body:CollectionEventIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 if body.channel not in ('whatsapp','phone','other'): raise HTTPException(422,'Canal inválido')
 if body.outcome not in ('no_reply','promise','negotiation','payment_reported','contacted','other'): raise HTTPException(422,'Resultado inválido')
 scoped(s,Customer,body.customer_id,u)
 if body.contract_id:
  c=scoped(s,Contract,body.contract_id,u)
  if c.customer_id!=body.customer_id: raise HTTPException(422,'Contrato não pertence ao cliente')
 event=CollectionEvent(tenant_id=u.tenant_id,customer_id=body.customer_id,contract_id=body.contract_id,channel=body.channel,outcome=body.outcome,notes=body.notes.strip(),follow_up_date=body.follow_up_date,created_by=u.id)
 s.add(event);s.flush();audit(s,u,'collection.recorded',event.id);s.commit()
 return {'id':event.id,'saved':True}

def person_roles(s,tenant_id):
 roles={}
 for cid,classification in s.execute(select(PersonRole.customer_id,PersonRole.classification).join(Customer,Customer.id==PersonRole.customer_id).where(Customer.tenant_id==tenant_id)):
  roles[cid]=set(('client','guarantor') if classification=='both' else (classification,))
 for client,guarantor in s.execute(select(Contract.customer_id,Contract.guarantor_id).where(Contract.tenant_id==tenant_id)):
  roles.setdefault(client,set()).add('client')
  if guarantor: roles.setdefault(guarantor,set()).add('guarantor')
 return roles

def set_person_role(s,cid,classification):
 if classification is None: return
 row=s.get(PersonRole,cid)
 if row: row.classification=classification
 else: s.add(PersonRole(customer_id=cid,classification=classification))

def ensure_guarantor_available(s,u,guarantor,previous=None):
 if not guarantor: return
 s.scalar(select(Customer).where(Customer.id==guarantor,Customer.tenant_id==u.tenant_id).with_for_update())
 q=select(Contract.id).where(Contract.tenant_id==u.tenant_id,Contract.guarantor_id==guarantor,Contract.status=='active')
 if previous: q=q.where(Contract.id!=previous)
 if s.scalar(q.limit(1)): raise HTTPException(409,'Fiador já vinculado a outro contrato ativo')

def validate_parties(s,u,client,guarantor,previous=None):
 scoped(s,Customer,client,u)
 if guarantor: scoped(s,Customer,guarantor,u)
 ensure_guarantor_available(s,u,guarantor,previous)
 if guarantor and client==guarantor: raise HTTPException(422,'Cliente não pode ser seu próprio fiador')
 roles=person_roles(s,u.tenant_id)
 for cid,role in ((client,'client'),(guarantor,'guarantor')):
  if cid and role not in roles.get(cid,set()): raise HTTPException(422,'Classifique a pessoa como cliente ou fiador no cadastro antes de selecioná-la')

@app.get('/customers')
def customers(u:User=Depends(actor),s:Session=Depends(db)):
 if not permissions_for(u) & {'customers','contracts','finance','collections','documents'}:
  # Maintenance needs only the contact selector, not personal records or documents.
  return [{'id':c.id,'name':c.name,'phone':c.phone} for c in s.scalars(select(Customer).where(Customer.tenant_id==u.tenant_id)).all()]
 busy=set(s.scalars(select(Contract.guarantor_id).where(Contract.tenant_id==u.tenant_id,Contract.status=='active')).all())
 roles=person_roles(s,u.tenant_id)
 return [{'id':c.id,'name':c.name,'phone':c.phone,'cpf':c.cpf,'email':c.email,'address':c.address,'roles':sorted(roles.get(c.id,set())), 'guarantor_busy':c.id in busy} for c in s.scalars(select(Customer).where(Customer.tenant_id==u.tenant_id)).all()]
@app.post('/customers',status_code=201)
def add_customer(body:CustomerIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 if s.scalar(select(Customer).where(Customer.tenant_id==u.tenant_id,Customer.cpf==body.cpf)): raise HTTPException(409,'CPF já cadastrado')
 c=Customer(tenant_id=u.tenant_id,**body.model_dump(exclude={'classification'}));s.add(c);s.flush();set_person_role(s,c.id,body.classification);audit(s,u,'customer.created',c.id);s.commit();return {'id':c.id}
@app.patch('/customers/{customer_id}')
def update_customer(customer_id:str,body:CustomerIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 customer=scoped(s,Customer,customer_id,u)
 other=s.scalar(select(Customer).where(Customer.tenant_id==u.tenant_id,Customer.cpf==body.cpf,Customer.id!=customer_id))
 if other: raise HTTPException(409,'CPF já cadastrado para outra pessoa')
 for key,value in body.model_dump(exclude={'classification'}).items(): setattr(customer,key,value)
 set_person_role(s,customer.id,body.classification)
 audit(s,u,'customer.updated',customer.id)
 s.commit()
 return {'saved':True,'id':customer.id}

class DeviceEdit(DeviceMetadata):
 model:Optional[str]=Field(default=None,min_length=2,max_length=120)
 imei:Optional[IMEI]=None
 cost_cents:Optional[int]=Field(default=None,ge=0)
 color:Optional[str]=Field(default=None,max_length=60)
 capacity:Optional[str]=Field(default=None,max_length=60)
 status:Optional[str]=None

# The device's stored status is its inventory/financial state. Open links
# take precedence in the status shown to users, without losing the stored state.
def device_links(s,u,d,exclude_contract_id=None):
 q=select(Contract.status).where(Contract.tenant_id==u.tenant_id,Contract.device_id==d.id)
 if exclude_contract_id:q=q.where(Contract.id!=exclude_contract_id)
 statuses=s.scalars(q).all()
 trade=s.scalar(select(TradeIn.id).where(TradeIn.tenant_id==u.tenant_id,TradeIn.device_id==d.id).limit(1))
 return statuses,bool(trade)

def repair_links(s,u,d):
 states=s.scalars(select(RepairOrder.status).where(RepairOrder.tenant_id==u.tenant_id,RepairOrder.inventory_device_id==d.id,RepairOrder.kind=='repair')).all()
 return any(state not in ('paid','cancelled') for state in states),bool(states)

def effective_status(d,statuses,repair_open):
 if repair_open:return 'maintenance','repair'
 if any(x in ('draft','active') for x in statuses):return 'rented','contract'
 return d.status,'manual'

def device_effective_status(s,u,d,exclude_contract_id=None):
 statuses,_=device_links(s,u,d,exclude_contract_id)
 repair_open,_=repair_links(s,u,d)
 return effective_status(d,statuses,repair_open)[0]

def device_flags(s,u,d,links=None,repairs=None,sales_history=None):
 statuses,trade=device_links(s,u,d) if links is None else links
 repair_open,repair_history=repair_links(s,u,d) if repairs is None else repairs
 manual=d.status in DEVICE_MANUAL_STATUSES
 sold_history=bool(s.scalar(select(DirectSale.id).where(DirectSale.tenant_id==u.tenant_id,DirectSale.device_id==d.id).limit(1))) if sales_history is None else sales_history
 return {'can_edit_full':not sold_history and not trade and not repair_open and all(x=='draft' for x in statuses) and manual,
         'can_delete':not sold_history and not statuses and not trade and not repair_history and manual,
         'can_toggle':not repair_open and not any(x in ('draft','active') for x in statuses) and manual}

def device_rows(s,u):
 all_devices=s.scalars(select(Device).where(Device.tenant_id==u.tenant_id)).all()
 contracts_by_device={}
 for device_id,status in s.execute(select(Contract.device_id,Contract.status).where(Contract.tenant_id==u.tenant_id)):
  contracts_by_device.setdefault(device_id,[]).append(status)
 trade_ids=set(s.scalars(select(TradeIn.device_id).where(TradeIn.tenant_id==u.tenant_id)).all())
 sale_history_ids=set(s.scalars(select(DirectSale.device_id).where(DirectSale.tenant_id==u.tenant_id)).all())
 repair_history=set(); repair_open=set()
 for device_id,status in s.execute(select(RepairOrder.inventory_device_id,RepairOrder.status).where(RepairOrder.tenant_id==u.tenant_id,RepairOrder.kind=='repair',RepairOrder.inventory_device_id.is_not(None))):
  repair_history.add(device_id)
  if status not in ('paid','cancelled'):repair_open.add(device_id)
 result=[]
 for d in all_devices:
  statuses=contracts_by_device.get(d.id,[])
  status,source=effective_status(d,statuses,d.id in repair_open)
  result.append({'id':d.id,'model':d.model,'imei':d.imei,'cost_cents':d.cost_cents,'sale_price_cents':d.sale_price_cents,'status':status,'status_source':source,'capacity':d.capacity,'color':d.color,'serial_number':d.serial_number,'battery_health':d.battery_health,
                 **device_flags(s,u,d,(statuses,d.id in trade_ids),(d.id in repair_open,d.id in repair_history),d.id in sale_history_ids)})
 return result

@app.get('/devices')
def devices(u:User=Depends(actor),s:Session=Depends(db)):
 return device_rows(s,u)
@app.post('/devices',status_code=201)
def add_device(body:DeviceIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 if s.scalar(select(Device).where(Device.tenant_id==u.tenant_id,Device.imei==body.imei)): raise HTTPException(409,'IMEI já cadastrado')
 d=Device(tenant_id=u.tenant_id,**body.model_dump());s.add(d);s.flush();audit(s,u,'device.created',d.id);s.commit();return {'id':d.id}
@app.patch('/devices/{device_id}')
def update_device_metadata(device_id:str,body:DeviceEdit,u:User=Depends(actor),s:Session=Depends(db)):
 d=s.scalar(select(Device).where(Device.id==device_id,Device.tenant_id==u.tenant_id).with_for_update())
 if not d: raise HTTPException(404,'Aparelho não encontrado')
 flags=device_flags(s,u,d)
 changes=body.model_dump(exclude_unset=True)
 for key,value in changes.items():
  if key=='status':
   if not flags['can_toggle'] or value not in DEVICE_MANUAL_STATUSES: raise HTTPException(409,'Alteração de situação não permitida')
  # The asking price is inventory metadata, not a historical purchase or contract value.
  elif key not in ('serial_number','battery_health','sale_price_cents'):
   if not flags['can_edit_full']: raise HTTPException(409,'Dados contratuais ou financeiros protegidos')
   if value is None: raise HTTPException(422,'Campo obrigatório: '+key)
   if key=='imei' and s.scalar(select(Device.id).where(Device.tenant_id==u.tenant_id,Device.imei==value,Device.id!=d.id)): raise HTTPException(409,'IMEI já cadastrado')
  setattr(d,key,(value.strip() or None) if key=='serial_number' and value is not None else value)
 audit(s,u,'device.status_changed' if 'status' in changes else 'device.updated',d.id);s.commit();return {'saved':True,'id':d.id}

@app.delete('/devices/{device_id}')
def delete_device(device_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 d=s.scalar(select(Device).where(Device.id==device_id,Device.tenant_id==u.tenant_id).with_for_update())
 if not d: raise HTTPException(404,'Aparelho não encontrado')
 if not device_flags(s,u,d)['can_delete']: raise HTTPException(409,'Aparelho com vínculo ou histórico não pode ser excluído')
 audit(s,u,'device.deleted',d.id);s.delete(d);s.commit();return {'deleted':True}
@app.post('/contracts',status_code=201)
def add_contract(body:ContractIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 validate_parties(s,u,body.customer_id,body.guarantor_id)
 d=s.scalar(select(Device).where(Device.id==body.device_id,Device.tenant_id==u.tenant_id).with_for_update())
 if not d: raise HTTPException(404,'Aparelho não encontrado')
 if device_effective_status(s,u,d)!='available': raise HTTPException(409,'Aparelho indisponível: já vinculado, em manutenção ou fora do estoque disponível')
 c=Contract(tenant_id=u.tenant_id,**body.model_dump());s.add(c);s.flush();audit(s,u,'contract.draft_created',c.id);s.commit();return {'id':c.id,'status':c.status}
@app.patch('/contracts/{contract_id}/document-review')
def review(contract_id:str,body:DocsIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 c=scoped(s,Contract,contract_id,u)
 if c.status!='draft': raise HTTPException(409,'Contrato não está em rascunho')
 # Estado informativo; a ativação exige arquivos aprovados individualmente.
 c.documents_approved=body.approved;audit(s,u,'contract.document_review_recorded',c.id);s.commit();return {'documents_approved':c.documents_approved}
@app.post('/contracts/{contract_id}/activate')
def activate(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 c=s.scalar(select(Contract).where(Contract.id==contract_id,Contract.tenant_id==u.tenant_id).with_for_update())
 if not c: raise HTTPException(404,'Registro não encontrado')
 if c.status!='draft': raise HTTPException(409,'Contrato não está em rascunho')
 if os.getenv('APP_ENV','development').lower()=='production':
  template=pathlib.Path(__file__).parent/'contract_template.txt'
  if not template.exists() or not contract_template_issues(template.read_text(encoding='utf-8'))['ready_for_signature']:
   raise HTTPException(409,'Ativação bloqueada: modelo contratual não está finalizado')
 if not c.guarantor_id: raise HTTPException(409,'Fiador obrigatório')
 ensure_guarantor_available(s,u,c.guarantor_id,c.id)
 if not c.signed_at or not c.delivered_at: raise HTTPException(409,'Registrar assinatura e entrega antes de ativar')
 docs=s.scalars(select(Document).where(Document.tenant_id==u.tenant_id,Document.contract_id==c.id)).all()
 latest={}
 for item in sorted(docs,key=lambda d:(d.created_at,d.id)):
  latest[item.kind]=item
 approved={kind for kind,item in latest.items() if item.status=='approved'}
 missing=REQUIRED_DOCUMENTS-approved
 if missing: raise HTTPException(409,{'message':'Documentação obrigatória não aprovada','missing':sorted(missing)})
 d=s.scalar(select(Device).where(Device.id==c.device_id,Device.tenant_id==u.tenant_id).with_for_update())
 if not d: raise HTTPException(404,'Aparelho não encontrado')
 if device_effective_status(s,u,d,exclude_contract_id=c.id)!='available': raise HTTPException(409,'Aparelho indisponível: confira outras associações ou O.S. abertas')
 if c.trade_in_cents and not s.scalar(select(TradeIn).where(TradeIn.tenant_id==u.tenant_id,TradeIn.contract_id==c.id)): raise HTTPException(409,'Cadastrar aparelho recebido como entrada')
 if not c.first_due: raise HTTPException(409,'Primeiro vencimento obrigatório')
 for i in range(c.installments_count):
  due=month_add(c.first_due,i)
  s.add(Installment(tenant_id=u.tenant_id,contract_id=c.id,number=i+1,amount_cents=c.installment_cents,due_at=due))
 c.status='active'; d.status='rented'; c.documents_approved=True
 audit(s,u,'contract.activated',c.id);s.commit()
 return {'id':c.id,'status':'active','installments_created':c.installments_count}
def contract_document_issues(latest):
 # Use the same required categories and latest-upload rule as activation/checklist.
 issues=[]
 for kind in sorted(REQUIRED_DOCUMENTS):
  status=latest.get(kind)
  if status=='approved': continue
  issues.append({'kind':kind,'status':'missing' if kind not in latest else 'rejected' if status=='rejected' else 'pending'})
 return issues

@app.get('/contracts')
def contracts(u:User=Depends(actor),s:Session=Depends(db)):
 items=s.scalars(select(Contract).where(Contract.tenant_id==u.tenant_id)).all()
 # Fetch metadata in one query, never the files themselves. Last upload wins.
 latest_by_contract={}
 if items:
  rows=s.execute(select(Document.contract_id,Document.kind,Document.status).where(
   Document.tenant_id==u.tenant_id,Document.kind.in_(REQUIRED_DOCUMENTS)
  ).order_by(Document.created_at,Document.id))
  for contract_id,kind,status in rows:
   latest_by_contract.setdefault(contract_id,{})[kind]=status
 return [{'id':c.id,'status':c.status,'customer_id':c.customer_id,'guarantor_id':c.guarantor_id,'device_id':c.device_id,'documents_approved':c.documents_approved,'installments_count':c.installments_count,'installment_cents':c.installment_cents,'entry_cents':c.entry_cents,'trade_in_cents':c.trade_in_cents,'residual_cents':c.residual_cents,'first_due':c.first_due.isoformat() if c.first_due else None,'document_issues':contract_document_issues(latest_by_contract.get(c.id,{}))} for c in items]
class ContractEditIn(BaseModel):
 customer_id:str
 guarantor_id:Optional[str]=None
 device_id:str
 installments_count:int=Field(ge=1,le=60)
 installment_cents:int=Field(ge=1)
 entry_cents:int=Field(ge=0)
 trade_in_cents:int=Field(ge=0)
 residual_cents:int=Field(ge=0)
 first_due:Optional[datetime]=None

@app.patch('/contracts/{contract_id}')
def edit_contract(contract_id:str,b:ContractEditIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 c=s.scalar(select(Contract).where(Contract.id==contract_id,Contract.tenant_id==u.tenant_id).with_for_update())
 if not c: raise HTTPException(404,'Registro não encontrado')
 if c.status not in ('draft','active'): raise HTTPException(409,'Contrato encerrado: edição bloqueada para preservar o encerramento')
 validate_parties(s,u,b.customer_id,b.guarantor_id,c.id)
 locked={d.id:d for d in s.scalars(select(Device).where(Device.tenant_id==u.tenant_id,Device.id.in_({c.device_id,b.device_id})).order_by(Device.id).with_for_update()).all()}
 device=locked.get(b.device_id);old=locked.get(c.device_id)
 if not device or not old: raise HTTPException(404,'Aparelho não encontrado')
 if device.id!=c.device_id:
  if device_effective_status(s,u,device)!='available': raise HTTPException(409,'Aparelho indisponível')
  if c.status=='active':
   old.status='available';device.status='rented'
 rows=s.scalars(select(Installment).where(Installment.tenant_id==u.tenant_id,Installment.contract_id==c.id).with_for_update()).all()
 financial_changed=(b.installments_count!=c.installments_count or b.installment_cents!=c.installment_cents or (b.first_due.date() if b.first_due else None)!=(c.first_due.date() if c.first_due else None))
 if c.status=='active' and financial_changed:
  if not b.first_due: raise HTTPException(409,'Primeiro vencimento obrigatório')
  receipts=historical_finance(s,u.tenant_id)
  by_number={p.number:p for p in rows}
  if len(by_number)!=len(rows): raise HTTPException(409,'Parcelas duplicadas: necessário conferir histórico')
  for p in rows:
   protected=p.status!='pending' or p.paid_at or p.proof_id or p.id in receipts
   if protected:
    if p.number>b.installments_count: raise HTTPException(409,'Não é possível excluir parcela com histórico de pagamento ou comprovante')
    continue
   if p.number>b.installments_count: s.delete(p)
   else:
    if b.installment_cents!=c.installment_cents: p.amount_cents=b.installment_cents
    if (b.first_due.date() if b.first_due else None)!=(c.first_due.date() if c.first_due else None): p.due_at=month_add(b.first_due,p.number-1)
  for n in range(1,b.installments_count+1):
   if n not in by_number: s.add(Installment(tenant_id=u.tenant_id,contract_id=c.id,number=n,amount_cents=b.installment_cents,due_at=month_add(b.first_due,n-1)))
 for key,value in b.model_dump().items(): setattr(c,key,value)
 if c.status=='draft': c.documents_approved=False
 audit(s,u,'contract.updated',c.id)
 s.commit()
 return {'saved':True,'id':c.id}

@app.post('/installments/{installment_id}/confirm')
def confirm(installment_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Permissão insuficiente')
 p=scoped(s,Installment,installment_id,u)
 if p.status=='paid': raise HTTPException(409,'Parcela já paga')
 contract=scoped(s,Contract,p.contract_id,u)
 if contract.status!='active': raise HTTPException(409,'Pagamento permitido somente para contrato ativo')
 if p.status=='review': raise HTTPException(409,'Comprovante aguardando análise; utilize a aprovação específica')
 p.status='paid';p.paid_at=datetime.now(timezone.utc);p.confirmed_by=u.id;audit(s,u,'installment.manually_confirmed',p.id);s.commit();return {'status':'paid'}

if __name__=='__main__':
 import uvicorn
 uvicorn.run(app,host='127.0.0.1',port=8000)

# ---- CANOG Gestão integrated workflows ----
REQUIRED_DOCUMENTS={'client_video','client_identity','client_residence','client_income','guarantor_identity','guarantor_residence','guarantor_income'}
OPTIONAL_CONTRACT_DOCUMENTS={'signed_contract'}
STORAGE=pathlib.Path(os.getenv('PRIVATE_STORAGE','./private_uploads')).resolve()
MAX_UPLOAD=30*1024*1024
ALLOWED={'application/pdf','image/jpeg','image/png','image/webp','video/mp4','video/quicktime'}

def file_signature_ok(raw,mime):
 if mime=='application/pdf': return raw.startswith(b'%PDF-')
 if mime=='image/png': return raw.startswith(b'\x89PNG\r\n\x1a\n')
 if mime=='image/jpeg': return raw.startswith(b'\xff\xd8\xff')
 if mime=='image/webp': return raw.startswith(b'RIFF') and raw[8:12]==b'WEBP'
 if mime in ('video/mp4','video/quicktime'): return len(raw)>12 and raw[4:8]==b'ftyp'
 return False

def month_add(dt,n):
 y=dt.year+(dt.month-1+n)//12; m=(dt.month-1+n)%12+1
 return dt.replace(year=y,month=m,day=min(dt.day,calendar.monthrange(y,m)[1]))

def r2_client():
 if not os.getenv('R2_BUCKET'): return None
 import boto3
 required=['R2_ENDPOINT','R2_ACCESS_KEY_ID','R2_SECRET_ACCESS_KEY']
 if any(not os.getenv(k) for k in required): raise RuntimeError('Configuração R2 incompleta')
 return boto3.client('s3',endpoint_url=os.environ['R2_ENDPOINT'],aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],region_name='auto')

def write_private(tenant,raw,suffix):
 if os.getenv('APP_ENV','development').lower()=='production' and not os.getenv('R2_BUCKET'):
  raise HTTPException(503,'Armazenamento privado R2 obrigatório em produção')
 key=f'{tenant}/{uuid.uuid4()}{suffix}'
 client=r2_client()
 if client:
  client.put_object(Bucket=os.environ['R2_BUCKET'],Key=key,Body=raw,ContentType='application/octet-stream',ServerSideEncryption='AES256')
  return 'r2:'+key
 folder=STORAGE/tenant;folder.mkdir(parents=True,exist_ok=True)
 path=folder/(str(uuid.uuid4())+suffix);path.write_bytes(raw)
 return str(path)

def read_private(path):
 if path.startswith('r2:'):
  client=r2_client()
  if not client: raise HTTPException(503,'Armazenamento R2 indisponível')
  try:return client.get_object(Bucket=os.environ['R2_BUCKET'],Key=path[3:])['Body'].read()
  except Exception:raise HTTPException(404,'Arquivo indisponível')
 file=pathlib.Path(path)
 if not file.is_file():raise HTTPException(404,'Arquivo indisponível')
 return file.read_bytes()

class SettingsIn(BaseModel):
 pix_key:str=Field(default='',max_length=200)
 pix_name:str=Field(default='',max_length=200)
 partner_share_pct:int=Field(default=20,ge=0,le=100)
class StatusIn(BaseModel): status:str
class EventIn(BaseModel): signed:bool=False; delivered:bool=False
class SimulateIn(BaseModel):
 price_cents:int=Field(ge=0); cost_cents:int=Field(ge=0)
 entry_cents:int=Field(ge=0); trade_in_cents:int=Field(default=0,ge=0)
 count:int=Field(ge=1,le=60); rate_pct:Decimal=Field(default=Decimal('8'),ge=0,le=100)
 mode:str=Field(default='price',pattern='^(price|negotiated)$')
 negotiated_installment_cents:int|None=Field(default=None,ge=0)
class PortalSetup(BaseModel): customer_id:str; password:str=Field(min_length=10)
class PortalLogin(BaseModel): cpf:str; password:str; tenant_id:str

# Direct phone sales are independent of rental contracts and the accessories PDV.
SALE_METHODS=('pix','cash','debit_card','credit_card','boleto','other')

def br_day(dt=None):
 value=dt or datetime.now(timezone.utc)
 if value.tzinfo is None: value=value.replace(tzinfo=timezone.utc)
 return value.astimezone(timezone(timedelta(hours=-3))).date()

class DirectPaymentIn(BaseModel):
 method:Literal['pix','cash','debit_card','credit_card','boleto','other']
 amount_cents:int=Field(gt=0,le=2147483647,strict=True)
 installments:int=Field(default=1,ge=1,le=60,strict=True)
 first_due:Optional[date]=None

class DirectSaleIn(BaseModel):
 device_id:str=Field(min_length=1,max_length=36)
 customer_id:Optional[str]=Field(default=None,max_length=36)
 buyer_name:str=Field(default='',max_length=160)
 buyer_phone:str=Field(default='',max_length=30)
 price_cents:int=Field(gt=0,le=2147483647,strict=True)
 payments:list[DirectPaymentIn]=Field(min_length=1,max_length=12)

class DirectSaleRefundIn(BaseModel):
 reason:str=Field(min_length=8,max_length=500)
 confirmed:bool=False

class DirectPaymentReverseIn(BaseModel):
 reason:str=Field(min_length=8,max_length=500)

def sale_payments_plan(body,today):
 if sum(p.amount_cents for p in body.payments)!=body.price_cents:
  raise HTTPException(422,'A soma das formas de pagamento deve ser igual ao valor da venda')
 plan=[]
 for group,p in enumerate(body.payments,1):
  if p.method=='boleto':
   if p.first_due is None or p.first_due<today:raise HTTPException(422,'Informe o primeiro vencimento do boleto a partir de hoje')
   if p.amount_cents<p.installments:raise HTTPException(422,'Valor insuficiente para a quantidade de boletos')
   regular,rest=divmod(p.amount_cents,p.installments)
   for i in range(p.installments):
    plan.append(dict(group_number=group,method=p.method,number=i+1,installments=p.installments,amount_cents=regular+(1 if i<rest else 0),due_at=month_add(p.first_due,i),status='pending'))
  else:
   if p.method!='credit_card' and p.installments!=1:raise HTTPException(422,'Somente cartão de crédito e boleto podem ser parcelados')
   if p.first_due is not None:raise HTTPException(422,'Vencimento somente para boleto')
   plan.append(dict(group_number=group,method=p.method,number=1,installments=p.installments,amount_cents=p.amount_cents,due_at=None,status='paid'))
 return plan

def direct_sale_payment_view(p):
 return {'id':p.id,'method':p.method,'group_number':p.group_number,'number':p.number,'installments':p.installments,'amount_cents':p.amount_cents,'status':p.status,'due_at':p.due_at.isoformat() if p.due_at else None,'paid_at':p.paid_at.isoformat() if p.paid_at else None,'paid_date':br_day(p.paid_at).isoformat() if p.paid_at else None,'last_reversal_reason':p.last_reversal_reason or ''}

def direct_sale_view(x,payments,include_phone=False,include_identity=True):
 return {'id':x.id,'device_id':x.device_id,'device_name':x.device_name,'customer_id':x.customer_id if include_identity else None,'buyer_name':(x.buyer_name or 'Não identificado') if include_identity else 'Não exibido','buyer_phone':x.buyer_phone if include_phone else '', 'price_cents':x.price_cents,'cost_cents':x.cost_cents,'status':x.status,'created_at':x.created_at.isoformat(),'sale_date':br_day(x.created_at).isoformat(),'cancelled_at':x.cancelled_at.isoformat() if x.cancelled_at else None,'cancel_reason':x.cancel_reason or '', 'payments':[direct_sale_payment_view(p) for p in payments]}

@app.get('/device-sales/customers')
def direct_sale_customers(u:User=Depends(actor),s:Session=Depends(db)):
 return [{'id':i,'name':name} for i,name in s.execute(select(Customer.id,Customer.name).where(Customer.tenant_id==u.tenant_id).order_by(Customer.name,Customer.id))]

@app.get('/device-sales')
def direct_sales(u:User=Depends(actor),s:Session=Depends(db)):
 sales=s.scalars(select(DirectSale).where(DirectSale.tenant_id==u.tenant_id).order_by(DirectSale.created_at.desc(),DirectSale.id.desc())).all()
 by_sale={}
 if sales:
  for p in s.scalars(select(DirectSalePayment).where(DirectSalePayment.tenant_id==u.tenant_id).order_by(DirectSalePayment.sale_id,DirectSalePayment.group_number,DirectSalePayment.number)):
   by_sale.setdefault(p.sale_id,[]).append(p)
 perms=permissions_for(u)
 show_phone=bool(perms&{'inventory','finance'})
 show_identity=bool(perms&{'inventory','finance','reports'})
 return [direct_sale_view(x,by_sale.get(x.id,[]),show_phone,show_identity) for x in sales]

@app.post('/device-sales',status_code=201)
def create_direct_sale(b:DirectSaleIn,u:User=Depends(actor),s:Session=Depends(db)):
 if 'inventory' not in permissions_for(u):raise HTTPException(403,'Permissão insuficiente')
 today=br_day()
 plan=sale_payments_plan(b,today)
 d=s.scalar(select(Device).where(Device.tenant_id==u.tenant_id,Device.id==b.device_id).with_for_update())
 if not d:raise HTTPException(404,'Aparelho não encontrado')
 if device_effective_status(s,u,d)!='available':raise HTTPException(409,'Somente aparelhos disponíveis podem ser vendidos')
 if s.scalar(select(DirectSale.id).where(DirectSale.tenant_id==u.tenant_id,DirectSale.device_id==d.id,DirectSale.status=='completed').limit(1)):
  raise HTTPException(409,'Este aparelho já possui uma venda registrada')
 buyer=b.buyer_name.strip();phone=b.buyer_phone.strip();customer_id=None
 if b.customer_id:
  c=scoped(s,Customer,b.customer_id,u);buyer=c.name;phone=c.phone or phone;customer_id=c.id
 if any(p.method=='boleto' for p in b.payments) and not buyer:
  raise HTTPException(422,'Informe o nome do comprador para acompanhar os boletos')
 now=datetime.now(timezone.utc)
 sale=DirectSale(tenant_id=u.tenant_id,device_id=d.id,device_name=' '.join(x for x in (d.model,d.capacity,d.color) if x)[:300],customer_id=customer_id,buyer_name=buyer,buyer_phone=phone,price_cents=b.price_cents,cost_cents=d.cost_cents,status='completed',created_at=now,created_by=u.id)
 s.add(sale);s.flush()
 payments=[]
 for row in plan:
  received=row['status']=='paid'
  payment=DirectSalePayment(tenant_id=u.tenant_id,sale_id=sale.id,**row,paid_at=now if received else None,confirmed_by=u.id if received else None)
  s.add(payment);payments.append(payment)
 d.status='sold'
 audit(s,u,'device_sale.created',sale.id);s.flush();result=direct_sale_view(sale,payments,True);s.commit();return result

def locked_direct_payment(s,u,payment_id):
 payment=s.scalar(select(DirectSalePayment).where(DirectSalePayment.tenant_id==u.tenant_id,DirectSalePayment.id==payment_id))
 if not payment:raise HTTPException(404,'Parcela não encontrada')
 sale=s.scalar(select(DirectSale).where(DirectSale.tenant_id==u.tenant_id,DirectSale.id==payment.sale_id).with_for_update())
 if not sale or sale.status!='completed':raise HTTPException(409,'Venda estornada ou indisponível')
 payment=s.scalar(select(DirectSalePayment).where(DirectSalePayment.tenant_id==u.tenant_id,DirectSalePayment.id==payment_id).with_for_update().execution_options(populate_existing=True))
 if payment.method!='boleto':raise HTTPException(409,'Operação disponível apenas para boletos')
 return payment

@app.post('/device-sales/payments/{payment_id}/confirm')
def direct_sale_confirm_payment(payment_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if 'finance' not in permissions_for(u):raise HTTPException(403,'Permissão insuficiente')
 p=locked_direct_payment(s,u,payment_id)
 if p.status!='pending':raise HTTPException(409,'Parcela já processada')
 p.status='paid';p.paid_at=datetime.now(timezone.utc);p.confirmed_by=u.id
 audit(s,u,'device_sale.payment_confirmed',p.id);s.commit();return {'status':'paid'}

@app.post('/device-sales/payments/{payment_id}/reverse')
def direct_sale_reverse_payment(payment_id:str,b:DirectPaymentReverseIn,u:User=Depends(actor),s:Session=Depends(db)):
 if 'finance' not in permissions_for(u):raise HTTPException(403,'Permissão insuficiente')
 if len(b.reason.strip())<8:raise HTTPException(422,'Informe o motivo do estorno')
 p=locked_direct_payment(s,u,payment_id)
 if p.status!='paid':raise HTTPException(409,'Parcela ainda não recebida')
 p.status='pending';p.last_reversal_reason=b.reason.strip();p.last_reversed_at=datetime.now(timezone.utc);p.paid_at=None;p.confirmed_by=None
 audit(s,u,'device_sale.payment_reversed',p.id);s.commit();return {'status':'pending'}

@app.post('/device-sales/{sale_id}/refund')
def refund_direct_sale(sale_id:str,b:DirectSaleRefundIn,u:User=Depends(actor),s:Session=Depends(db)):
 if 'inventory' not in permissions_for(u):raise HTTPException(403,'Permissão insuficiente')
 if not b.confirmed or len(b.reason.strip())<8:raise HTTPException(422,'Informe o motivo e confirme a devolução física e financeira')
 x=scoped(s,DirectSale,sale_id,u)
 d=s.scalar(select(Device).where(Device.tenant_id==u.tenant_id,Device.id==x.device_id).with_for_update())
 if not d:raise HTTPException(409,'Aparelho da venda não encontrado')
 x=s.scalar(select(DirectSale).where(DirectSale.tenant_id==u.tenant_id,DirectSale.id==sale_id).with_for_update().execution_options(populate_existing=True))
 if x.status!='completed':raise HTTPException(409,'Venda já estornada')
 if device_effective_status(s,u,d)!='sold':raise HTTPException(409,'Situação do aparelho incompatível com o estorno')
 payments=s.scalars(select(DirectSalePayment).where(DirectSalePayment.tenant_id==u.tenant_id,DirectSalePayment.sale_id==x.id).with_for_update()).all()
 x.status='refunded';x.cancel_reason=b.reason.strip();x.cancelled_at=datetime.now(timezone.utc);x.cancelled_by=u.id
 for p in payments:p.status='refunded' if p.status=='paid' else 'cancelled'
 d.status='available'
 audit(s,u,'device_sale.refunded',x.id);s.commit();return {'status':'refunded'}

def device_sale_totals(s,tenant):
 sales=s.scalars(select(DirectSale).where(DirectSale.tenant_id==tenant,DirectSale.status=='completed')).all()
 pay=s.scalars(select(DirectSalePayment).join(DirectSale,DirectSale.id==DirectSalePayment.sale_id).where(DirectSalePayment.tenant_id==tenant,DirectSale.tenant_id==tenant,DirectSale.status=='completed')).all()
 today=br_day()
 return {'device_sales_count':len(sales),'device_sales_cents':sum(x.price_cents for x in sales),'device_sales_received_cents':sum(p.amount_cents for p in pay if p.status=='paid'),'device_sales_receivable_cents':sum(p.amount_cents for p in pay if p.status=='pending'),'device_sales_overdue_cents':sum(p.amount_cents for p in pay if p.status=='pending' and p.due_at and p.due_at<today),'device_sales_gross_margin_cents':sum(x.price_cents-x.cost_cents for x in sales)}


@app.get('/dashboard/receipts')
def dashboard_receipts(u:User=Depends(actor),s:Session=Depends(db)):
 historical=historical_finance(s,u.tenant_id)
 ps=s.scalars(select(Installment).where(Installment.tenant_id==u.tenant_id,Installment.status=='paid')).all()
 return [{'amount':p.amount_cents,'date':p.paid_at.isoformat() if p.paid_at else None} for p in ps if p.id not in historical]+[{'amount':r.amount_cents,'date':r.paid_at.isoformat() if r.paid_at else None} for r in historical.values()]

@app.get('/reports/overview')
@app.get('/dashboard')
def dashboard(u:User=Depends(actor),s:Session=Depends(db)):
 contracts=s.scalars(select(Contract).where(Contract.tenant_id==u.tenant_id)).all()
 active={c.id for c in contracts if c.status=='active'}
 installments=s.scalars(select(Installment).where(Installment.tenant_id==u.tenant_id)).all()
 now=datetime.now(timezone.utc)
 open_ps=[p for p in installments if p.contract_id in active and p.status!='paid']
 def aware(dt): return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
 return {'active_contracts':len(active),'draft_contracts':sum(c.status=='draft' for c in contracts),
  'received_cents':sum(p.amount_cents for p in installments if p.status=='paid' and p.id not in historical_finance(s,u.tenant_id))+sum(r.amount_cents for r in historical_finance(s,u.tenant_id).values()),
  'outstanding_cents':sum(p.amount_cents for p in open_ps),
  'overdue_count':sum(aware(p.due_at)<now for p in open_ps),
  'pending_proofs':sum(p.status=='review' for p in open_ps),**device_sale_totals(s,u.tenant_id)}

def simulate_financial_schedule(b:SimulateIn):
 """Transparent simulation: Price amortization OR manually negotiated fixed installments.

 Negotiated installments are a commercial price, not an inferred interest rate.
 Neither mode claims to reproduce the unavailable original CANOG formula.
 """
 if b.entry_cents+b.trade_in_cents>b.price_cents:
  raise HTTPException(422,'Entrada total não pode superar o preço')
 principal=b.price_cents-b.entry_cents-b.trade_in_cents
 rows=[]
 if b.mode=='negotiated':
  if b.negotiated_installment_cents is None:
   raise HTTPException(422,'Informe o valor da parcela negociada')
  nominal=b.negotiated_installment_cents
  if nominal*b.count<principal:
   raise HTTPException(422,'Parcelas negociadas não cobrem o saldo financiado; revise os valores')
  # No invented interest/amortization for a negotiated commercial installment.
  rows=[{'number':n,'interest_cents':None,'principal_cents':None,
         'amount_cents':nominal,'remaining_cents':None} for n in range(1,b.count+1)]
  total_installments=nominal*b.count
  total_interest=None
  formula='negotiated_fixed_installment'
  notice='Parcela definida manualmente; o excedente sobre o saldo não é classificado como juros contratuais.'
 else:
  rate=b.rate_pct/Decimal(100)
  if principal==0: nominal=0
  elif rate==0: nominal=int((Decimal(principal)/b.count).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
  else:
   amount=Decimal(principal)*rate/(Decimal(1)-(Decimal(1)+rate)**(-b.count))
   nominal=int(amount.quantize(Decimal('1'),rounding=ROUND_HALF_UP))
  balance=principal
  for number in range(1,b.count+1):
   interest=int((Decimal(balance)*rate).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
   due=balance+interest if number==b.count else min(nominal,balance+interest)
   amortization=due-interest
   balance-=amortization
   rows.append({'number':number,'interest_cents':interest,'principal_cents':amortization,
                'amount_cents':due,'remaining_cents':balance})
  total_installments=sum(row['amount_cents'] for row in rows)
  total_interest=total_installments-principal
  formula='price_provisional'
  notice='Tabela Price ilustrativa; taxa por parcela. Não foi validada contra o simulador original.'
 total=b.entry_cents+b.trade_in_cents+total_installments
 gross=total-b.cost_cents
 return {'mode':b.mode,'installment_cents':nominal,'last_installment_cents':rows[-1]['amount_cents'],
  'installments_total_cents':total_installments,'schedule':rows,
  'total_cents':total,'gross_margin_cents':gross,'principal_cents':principal,
  'total_interest_cents':total_interest,
  'commercial_excess_cents':total_installments-principal if b.mode=='negotiated' else None,
  'cash_entry_cents':b.entry_cents,'trade_in_value_cents':b.trade_in_cents,
  'roi_pct':str((Decimal(gross)*100/Decimal(b.cost_cents)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)) if b.cost_cents else None,
  'formula':formula,'validated_against_original':False,
  'rate_basis':'per_installment' if b.mode=='price' else None,
  'notice':notice,
  'margin_notice':'Margem bruta projetada, incluindo valor atribuído ao aparelho de entrada; não é lucro realizado nem fluxo de caixa.'}

@app.post('/simulate')
def simulate(b:SimulateIn,u:User=Depends(actor)):
 return simulate_financial_schedule(b)

@app.get('/installments')
def installments(contract_id:Optional[str]=None,u:User=Depends(actor),s:Session=Depends(db)):
 q=select(Installment).where(Installment.tenant_id==u.tenant_id)
 if contract_id: scoped(s,Contract,contract_id,u);q=q.where(Installment.contract_id==contract_id)
 return [{'id':p.id,'contract_id':p.contract_id,'number':p.number,'amount_cents':p.amount_cents,'due_at':p.due_at.isoformat(),'status':p.status,'proof_id':p.proof_id} for p in s.scalars(q.order_by(Installment.due_at)).all()]

@app.post('/contracts/{contract_id}/events')
def events(contract_id:str,b:EventIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 c=scoped(s,Contract,contract_id,u)
 if c.status!='draft': raise HTTPException(409,'Contrato não está em rascunho')
 if b.signed: c.signed_at=datetime.now(timezone.utc)
 if b.delivered: c.delivered_at=datetime.now(timezone.utc)
 audit(s,u,'contract.events_recorded',c.id);s.commit()
 return {'signed':bool(c.signed_at),'delivered':bool(c.delivered_at)}

@app.get('/contracts/{contract_id}/documents')
def documents(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Acesso restrito')
 scoped(s,Contract,contract_id,u)
 return [{'id':d.id,'kind':d.kind,'filename':d.filename,'status':d.status,'mime':d.mime} for d in s.scalars(select(Document).where(Document.tenant_id==u.tenant_id,Document.contract_id==contract_id)).all()]

@app.post('/contracts/{contract_id}/documents',status_code=201)
async def upload_document(contract_id:str,kind:str=Form(...),file:UploadFile=File(...),u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 c=scoped(s,Contract,contract_id,u)
 optional=kind in OPTIONAL_CONTRACT_DOCUMENTS
 if kind not in REQUIRED_DOCUMENTS and not optional: raise HTTPException(422,'Categoria inválida')
 if c.status!='draft' and not optional: raise HTTPException(409,'Upload somente em rascunhos')
 if kind=='signed_contract' and file.content_type not in ('application/pdf','image/jpeg','image/png','image/webp'): raise HTTPException(415,'Envie o contrato assinado em PDF ou imagem')
 if kind.endswith('video') and file.content_type not in ('video/mp4','video/quicktime'): raise HTTPException(415,'Vídeo obrigatório para esta categoria')
 if file.content_type not in ALLOWED: raise HTTPException(415,'Formato não permitido')
 raw=await file.read(MAX_UPLOAD+1)
 if len(raw)>MAX_UPLOAD: raise HTTPException(413,'Arquivo acima do limite de 30 MB')
 if not file_signature_ok(raw,file.content_type): raise HTTPException(415,'Conteúdo do arquivo não corresponde ao formato informado')
 suffix={ 'application/pdf':'.pdf','image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp','video/mp4':'.mp4','video/quicktime':'.mov'}[file.content_type]
 path=write_private(u.tenant_id,raw,suffix)
 d=Document(tenant_id=u.tenant_id,contract_id=contract_id,kind=kind,filename=(file.filename or 'arquivo')[:200],path=path,mime=file.content_type,uploaded_by=u.id,status='archived' if optional else 'pending')
 s.add(d);s.flush();audit(s,u,'document.uploaded',d.id);s.commit();return {'id':d.id,'status':d.status}

@app.patch('/documents/{document_id}/review')
def document_review(document_id:str,b:StatusIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 d=scoped(s,Document,document_id,u)
 if d.kind in OPTIONAL_CONTRACT_DOCUMENTS: raise HTTPException(409,'Documento arquivado não exige aprovação')
 if b.status not in ('approved','rejected'): raise HTTPException(422,'Status inválido')
 contract=scoped(s,Contract,d.contract_id,u)
 if contract.status!='draft': raise HTTPException(409,'Revisão somente antes da ativação')
 d.status=b.status;audit(s,u,'document.reviewed',d.id);s.commit();return {'status':d.status}

@app.get('/documents/{document_id}/download')
def document_download(document_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Acesso restrito')
 d=scoped(s,Document,document_id,u)
 if 'documents' not in permissions_for(u):
  # Finance can verify installment proofs, never other contractual documents.
  if 'finance' not in permissions_for(u) or d.kind!='pix_proof' or not s.scalar(select(Installment.id).where(Installment.tenant_id==u.tenant_id,Installment.contract_id==d.contract_id,Installment.proof_id==d.id).limit(1)):
   raise HTTPException(403,'Permissão insuficiente')
 return Response(content=read_private(d.path),media_type=d.mime,headers={'Content-Disposition':'attachment; filename="documento"','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

@app.get('/settings')
def get_settings(u:User=Depends(actor),s:Session=Depends(db)):
 st=s.get(StoreSettings,u.tenant_id)
 return {'pix_key':st.pix_key if st else '', 'pix_name':st.pix_name if st else '', 'partner_share_pct':st.partner_share_pct if st else 20,'has_qr':bool(st and st.pix_qr_path)}
@app.put('/settings')
def put_settings(b:SettingsIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role!='admin': raise HTTPException(403,'Apenas administrador')
 st=s.get(StoreSettings,u.tenant_id)
 if not st: st=StoreSettings(tenant_id=u.tenant_id);s.add(st)
 st.pix_key=b.pix_key;st.pix_name=b.pix_name;st.partner_share_pct=b.partner_share_pct
 audit(s,u,'settings.updated',u.tenant_id);s.commit();return {'saved':True}
@app.post('/settings/pix-qr')
async def pix_qr(file:UploadFile=File(...),u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 if file.content_type not in ('image/png','image/jpeg','image/webp'): raise HTTPException(415,'Imagem inválida')
 raw=await file.read(2*1024*1024+1)
 if len(raw)>2*1024*1024: raise HTTPException(413,'Imagem grande demais')
 if not file_signature_ok(raw,file.content_type): raise HTTPException(415,'Imagem inválida')
 st=s.get(StoreSettings,u.tenant_id)
 if not st: st=StoreSettings(tenant_id=u.tenant_id);s.add(st)
 st.pix_qr_path=write_private(u.tenant_id,raw,'.png' if file.content_type=='image/png' else '.jpg')
 audit(s,u,'pix.qr_updated',u.tenant_id);s.commit();return {'saved':True}

@app.post('/portal/access')
def portal_access(b:PortalSetup,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 scoped(s,Customer,b.customer_id,u)
 cred=s.scalar(select(PortalCredential).where(PortalCredential.tenant_id==u.tenant_id,PortalCredential.customer_id==b.customer_id))
 if not cred: cred=PortalCredential(tenant_id=u.tenant_id,customer_id=b.customer_id);s.add(cred)
 cred.password_hash=pw_hash(b.password);audit(s,u,'portal.access_set',b.customer_id);s.commit();return {'saved':True}
@app.post('/portal/login')
def portal_login(b:PortalLogin,s:Session=Depends(db)):
 if not SECRET: raise HTTPException(503,'JWT_SECRET não configurado')
 customers=s.scalars(select(Customer).where(Customer.cpf==b.cpf,Customer.tenant_id==b.tenant_id)).all()
 for c in customers:
  cred=s.scalar(select(PortalCredential).where(PortalCredential.customer_id==c.id,PortalCredential.tenant_id==c.tenant_id))
  if cred and pw_verify(b.password,cred.password_hash):
   token=jwt.encode({'sub':c.id,'tenant':c.tenant_id,'aud':'portal','exp':datetime.now(timezone.utc)+timedelta(hours=2)},SECRET,algorithm='HS256')
   return {'access_token':token,'token_type':'bearer'}
 raise HTTPException(401,'Credenciais inválidas')

def portal_actor(authorization:Optional[str]=Header(None),s:Session=Depends(db)):
 if not SECRET or not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Token ausente')
 try: payload=jwt.decode(authorization[7:],SECRET,algorithms=['HS256'],audience='portal')
 except jwt.PyJWTError: raise HTTPException(401,'Token inválido')
 c=s.scalar(select(Customer).where(Customer.id==payload.get('sub'),Customer.tenant_id==payload.get('tenant')))
 if not c: raise HTTPException(401,'Cliente inválido')
 return c
@app.get('/portal/me')
def portal_me(c:Customer=Depends(portal_actor),s:Session=Depends(db)):
 contracts=s.scalars(select(Contract).where(Contract.tenant_id==c.tenant_id,Contract.customer_id==c.id,Contract.status!='draft')).all()
 ids=[x.id for x in contracts]
 installments=s.scalars(select(Installment).where(Installment.tenant_id==c.tenant_id,Installment.contract_id.in_(ids))).all() if ids else []
 st=s.get(StoreSettings,c.tenant_id)
 return {'name':c.name,'contracts':[{'id':x.id,'status':x.status,'installments_count':x.installments_count} for x in contracts],
 'installments':[{'id':p.id,'contract_id':p.contract_id,'number':p.number,'amount_cents':p.amount_cents,'due_at':p.due_at.isoformat(),'status':p.status} for p in installments],
 'pix_key':st.pix_key if st else '','pix_name':st.pix_name if st else '', 'has_qr':bool(st and st.pix_qr_path)}
@app.get('/portal/pix-qr')
def portal_pix_qr(c:Customer=Depends(portal_actor),s:Session=Depends(db)):
 st=s.get(StoreSettings,c.tenant_id)
 if not st or not st.pix_qr_path: raise HTTPException(404,'QR não configurado')
 return Response(content=read_private(st.pix_qr_path),media_type='image/png' if st.pix_qr_path.endswith('.png') else 'image/jpeg',headers={'Cache-Control':'no-store'})
@app.post('/portal/installments/{installment_id}/proof')
async def portal_proof(installment_id:str,file:UploadFile=File(...),c:Customer=Depends(portal_actor),s:Session=Depends(db)):
 p=s.scalar(select(Installment).where(Installment.id==installment_id,Installment.tenant_id==c.tenant_id))
 if not p: raise HTTPException(404,'Parcela não encontrada')
 contract=s.scalar(select(Contract).where(Contract.id==p.contract_id,Contract.tenant_id==c.tenant_id,Contract.customer_id==c.id))
 if not contract or contract.status!='active': raise HTTPException(409,'Comprovante permitido somente para contrato ativo')
 if p.status=='paid': raise HTTPException(409,'Parcela quitada')
 if p.status=='review': raise HTTPException(409,'Comprovante já enviado; aguarde conferência')
 if file.content_type not in ('application/pdf','image/png','image/jpeg'): raise HTTPException(415,'Comprovante inválido')
 raw=await file.read(5*1024*1024+1)
 if len(raw)>5*1024*1024: raise HTTPException(413,'Limite de 5 MB')
 if not file_signature_ok(raw,file.content_type): raise HTTPException(415,'Arquivo inválido')
 d=Document(tenant_id=c.tenant_id,contract_id=contract.id,kind='pix_proof',filename=(file.filename or 'comprovante')[:200],path=write_private(c.tenant_id,raw,'.pdf' if file.content_type=='application/pdf' else '.png' if file.content_type=='image/png' else '.jpg'),mime=file.content_type,uploaded_by=c.id)
 s.add(d);s.flush();p.proof_id=d.id;p.status='review';audit(s,c,'installment.proof_submitted',p.id);s.commit();return {'status':'review'}

@app.get('/contracts/{contract_id}/pdf')
def contract_pdf(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Acesso restrito')
 from legal_pdf import generate
 c=scoped(s,Contract,contract_id,u)
 customer=scoped(s,Customer,c.customer_id,u)
 guarantor=scoped(s,Customer,c.guarantor_id,u) if c.guarantor_id else None
 device=scoped(s,Device,c.device_id,u)
 details=s.scalar(select(ContractLegalDetails).where(ContractLegalDetails.contract_id==c.id,ContractLegalDetails.tenant_id==u.tenant_id))
 details=effective_legal_details(s,c,details)
 missing=missing_legal_data(c,customer,guarantor,device,details)
 if missing: raise HTTPException(422,'Preencha somente os campos pendentes: '+', '.join(missing))
 template=pathlib.Path(__file__).parent/'contract_modelo_aprovado.pdf'
 if not template.is_file(): raise HTTPException(503,'PDF jurídico aprovado não instalado no backend')
 try:
  if c.status=='draft' or details.template_version==2:
   from legal_pdf_v2 import generate_v2
   result=generate_v2(c,customer,guarantor,device,details)
  else: result=generate(template.read_bytes(),c,customer,guarantor,device,details)
 except ValueError as exc: raise HTTPException(422,str(exc))
 audit(s,u,'contract.legal_pdf_generated',c.id);s.commit()
 return Response(content=result,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="contrato-canog-{c.id}.pdf"','Cache-Control':'no-store'})


class ReasonIn(BaseModel):
 reason:str=Field(min_length=8,max_length=500)

@app.post('/contracts/{contract_id}/cancel-draft')
def cancel_draft(contract_id:str,b:ReasonIn,u:User=Depends(actor),s:Session=Depends(db)):
 c=s.scalar(select(Contract).where(Contract.id==contract_id,Contract.tenant_id==u.tenant_id).with_for_update())
 if not c:raise HTTPException(404,'Contrato não encontrado')
 if c.status!='draft':raise HTTPException(409,'Apenas rascunhos podem ser cancelados por esta ação')
 if c.signed_at or c.delivered_at:raise HTTPException(409,'Contrato com assinatura ou entrega registrada: não é possível cancelar como rascunho')
 if s.scalar(select(TradeIn.id).where(TradeIn.tenant_id==u.tenant_id,TradeIn.contract_id==c.id)) or s.scalar(select(Installment.id).where(Installment.tenant_id==u.tenant_id,Installment.contract_id==c.id).limit(1)):
  raise HTTPException(409,'Rascunho possui troca ou parcelas vinculadas; revise antes de cancelar')
 d=s.scalar(select(Device).where(Device.id==c.device_id,Device.tenant_id==u.tenant_id).with_for_update())
 if not d:raise HTTPException(404,'Aparelho não encontrado')
 if len(b.reason.strip())<8:raise HTTPException(422,'Informe um motivo com pelo menos 8 caracteres')
 c.status='cancelled';s.flush()
 state=device_effective_status(s,u,d)
 audit(s,u,'contract.draft_cancelled:'+b.reason.strip()[:45],c.id);s.commit()
 return {'status':'cancelled','device_status':state}

@app.post('/installments/{installment_id}/reverse')
def reverse_payment(installment_id:str,b:ReasonIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 p=scoped(s,Installment,installment_id,u)
 if p.status!='paid': raise HTTPException(409,'Parcela não está quitada')
 p.status='pending';p.paid_at=None;p.confirmed_by=None
 audit(s,u,'installment.reversed:'+b.reason[:40],p.id);s.commit()
 return {'status':'pending'}

@app.post('/installments/{installment_id}/reject-proof')
def reject_proof(installment_id:str,b:ReasonIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 p=scoped(s,Installment,installment_id,u)
 if p.status!='review': raise HTTPException(409,'Parcela não está aguardando análise')
 proof=scoped(s,Document,p.proof_id,u) if p.proof_id else None
 if proof: proof.status='rejected'
 p.status='pending';p.proof_id=None;audit(s,u,'installment.proof_rejected:'+b.reason[:40],p.id);s.commit()
 return {'status':'pending'}

@app.post('/installments/{installment_id}/approve-proof')
def approve_proof(installment_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 p=scoped(s,Installment,installment_id,u)
 if p.status!='review' or not p.proof_id: raise HTTPException(409,'Parcela não possui comprovante aguardando análise')
 contract=scoped(s,Contract,p.contract_id,u)
 if contract.status!='active': raise HTTPException(409,'Contrato não está ativo')
 proof=scoped(s,Document,p.proof_id,u)
 if proof.contract_id!=contract.id or proof.kind!='pix_proof' or proof.status!='pending':
  raise HTTPException(409,'Comprovante inválido para esta parcela')
 proof.status='approved'
 p.status='paid';p.paid_at=datetime.now(timezone.utc);p.confirmed_by=u.id
 audit(s,u,'installment.proof_approved',p.id);s.commit()
 return {'status':'paid','proof_id':proof.id}

@app.get('/reports/upcoming-due')
def upcoming_due(days:int=7,u:User=Depends(actor),s:Session=Depends(db)):
 # Operational alert: only active contracts, pending/review payments, and tenant-owned data.
 if days<1 or days>31: raise HTTPException(422,'Período deve ser entre 1 e 31 dias')
 today=datetime.now(timezone.utc).date()
 limit=today+timedelta(days=days)
 active_ids=set(s.scalars(select(Contract.id).where(Contract.tenant_id==u.tenant_id,Contract.status=='active')).all())
 pending=s.scalars(select(Installment).where(Installment.tenant_id==u.tenant_id,Installment.status.in_(['pending','review']))).all()
 due=[];overdue=[]
 for item in pending:
  if item.contract_id not in active_ids: continue
  due_date=item.due_at.date()
  record={'installment_id':item.id,'contract_id':item.contract_id,'number':item.number,
          'due_date':due_date.isoformat(),'amount_cents':item.amount_cents,'status':item.status}
  if due_date<today: overdue.append(record)
  elif due_date<=limit: due.append(record)
 return {'days':days,'upcoming':sorted(due,key=lambda x:(x['due_date'],x['contract_id'],x['number'])),
         'overdue':sorted(overdue,key=lambda x:(x['due_date'],x['contract_id'],x['number'])),
         'upcoming_total_cents':sum(x['amount_cents'] for x in due),
         'overdue_total_cents':sum(x['amount_cents'] for x in overdue)}

@app.get('/reports/financial')
def financial_report(u:User=Depends(actor),s:Session=Depends(db)):
 ps=s.scalars(select(Installment).where(Installment.tenant_id==u.tenant_id)).all()
 cs=s.scalars(select(Contract).where(Contract.tenant_id==u.tenant_id)).all()
 ds=s.scalars(select(Device).where(Device.tenant_id==u.tenant_id)).all()
 active_ids={c.id for c in cs if c.status=='active'}
 now=datetime.now(timezone.utc)
 open_ps=[p for p in ps if p.contract_id in active_ids and p.status!='paid']
 return {'received_cents':sum(p.amount_cents for p in ps if p.status=='paid' and p.id not in historical_finance(s,u.tenant_id))+sum(r.amount_cents for r in historical_finance(s,u.tenant_id).values()),
 'receivable_cents':sum(p.amount_cents for p in open_ps),
 'overdue_cents':sum(p.amount_cents for p in open_ps if (p.due_at.replace(tzinfo=timezone.utc) if p.due_at.tzinfo is None else p.due_at)<now),
 'invested_cents':sum(d.cost_cents for d in ds if d.status=='rented'),
 'contracts_by_status':{x:sum(c.status==x for c in cs) for x in ('draft','active','returned','acquired','cancelled')},
 'disclaimer':'Os valores de locação incluem apenas parcelas confirmadas. Vendas diretas são discriminadas separadamente. Entradas de locação, trocas e despesas não estão conciliadas. Não interpretar recebimentos como lucro realizado.',**device_sale_totals(s,u.tenant_id)}

@app.get('/reports/cost-recovery')
def cost_recovery_report(u:User=Depends(actor),s:Session=Depends(db)):
 """Conservative realized-profit calculation from confirmed installment receipts only.

 Cash down payments are not recognized without an explicit receipt event; trade-ins
 are assets, not cash. Cost recovery precedes realized profit and partner share.
 """
 cs=s.scalars(select(Contract).where(Contract.tenant_id==u.tenant_id,Contract.status!='draft')).all()
 ps=s.scalars(select(Installment).where(Installment.tenant_id==u.tenant_id,Installment.status=='paid')).all()
 ds={d.id:d for d in s.scalars(select(Device).where(Device.tenant_id==u.tenant_id)).all()}
 st=s.get(StoreSettings,u.tenant_id)
 pct=st.partner_share_pct if st else 20
 paid_by_contract={}
 for p in ps: paid_by_contract[p.contract_id]=paid_by_contract.get(p.contract_id,0)+p.amount_cents
 rows=[]
 for c in cs:
  d=ds.get(c.device_id)
  if not d: continue
  received=paid_by_contract.get(c.id,0)
  recovered=min(received,d.cost_cents)
  realized=max(0,received-d.cost_cents)
  partner=realized*pct//100
  rows.append({'contract_id':c.id,'status':c.status,'device_id':d.id,
   'device_cost_cents':d.cost_cents,'confirmed_installments_cents':received,
   'cost_recovered_cents':recovered,'cost_to_recover_cents':max(0,d.cost_cents-received),
   'realized_profit_cents':realized,'partner_share_cents':partner,
   'company_profit_cents':realized-partner})
 return {'partner_share_pct':pct,'contracts':rows,
  'totals':{k:sum(r[k] for r in rows) for k in ('confirmed_installments_cents','cost_recovered_cents','cost_to_recover_cents','realized_profit_cents','partner_share_cents','company_profit_cents')},
  'accounting_scope':'Somente parcelas confirmadas. Entradas em dinheiro, trocas, custos extras, estornos e valor residual exigem conciliação específica antes do lucro definitivo.',
  'is_final_profit':False}

@app.get('/portal/contracts/{contract_id}/summary')
def portal_contract_summary(contract_id:str,c:Customer=Depends(portal_actor),s:Session=Depends(db)):
 contract=s.scalar(select(Contract).where(Contract.id==contract_id,Contract.tenant_id==c.tenant_id,Contract.customer_id==c.id,Contract.status!='draft'))
 if not contract: raise HTTPException(404,'Contrato não encontrado')
 d=s.scalar(select(Device).where(Device.id==contract.device_id,Device.tenant_id==c.tenant_id))
 return {'id':contract.id,'status':contract.status,'device':d.model if d else '',
 'installments_count':contract.installments_count,'installment_cents':contract.installment_cents,
 'entry_cents':contract.entry_cents,'residual_cents':contract.residual_cents}

def contract_template_issues(raw:str):
 """Report template placeholders; do not silently change legally relevant wording."""
 tokens=sorted(set(re.findall(r'\{\{[A-Z_]+\}\}',raw)))
 legacy=[]
 for line_number,line in enumerate(raw.splitlines(),1):
  if re.search(r'X{4,}',line):
   legacy.append({'line':line_number,'excerpt':line.strip()[:140]})
 return {'unresolved_tokens':tokens,'legacy_placeholders':legacy,
         'ready_for_signature':not tokens and not legacy}

def effective_legal_details(s, contract, details):
 from types import SimpleNamespace
 fields=('customer_postal_code','customer_marital_status','customer_occupation','guarantor_postal_code','activation_fee_cents','contract_end_date','inspection_date','contract_date','customer_instagram','guarantor_instagram','guarantor_marital_status','device_condition','entry_payment_method','template_version')
 values={k:getattr(details,k,None) for k in fields}
 inspection=s.scalar(select(DeviceInspection).where(DeviceInspection.contract_id==contract.id,DeviceInspection.tenant_id==contract.tenant_id))
 if not values['contract_date'] and contract.signed_at: values['contract_date']=contract.signed_at.date()
 if not values['inspection_date'] and inspection and inspection.inspected_at: values['inspection_date']=inspection.inspected_at.date()
 return SimpleNamespace(**values)

def missing_legal_data(contract,customer,guarantor,device,details=None):
 required=[('Nome do cliente',customer.name),('CPF do cliente',customer.cpf),('Endereço do cliente',customer.address),('Telefone do cliente',customer.phone),('E-mail do cliente',customer.email),('Fiador',guarantor),('Nome do fiador',getattr(guarantor,'name',None)),('CPF do fiador',getattr(guarantor,'cpf',None)),('Endereço do fiador',getattr(guarantor,'address',None)),('Modelo do aparelho',device.model),('IMEI',device.imei),('Cor do aparelho',device.color),('Capacidade do aparelho',device.capacity),('Primeiro vencimento',contract.first_due)]
 required += [(label,getattr(details,key,None)) for label,key in [('CEP do cliente','customer_postal_code'),('CEP do fiador','guarantor_postal_code'),('Taxa de ativação','activation_fee_cents'),('Data de término','contract_end_date'),('Data da vistoria','inspection_date'),('Data do contrato','contract_date')]]
 if contract.status=='draft' or getattr(details,'template_version',None)==2:
  required += [('Número de série',device.serial_number),('Telefone do fiador',getattr(guarantor,'phone',None))]
  required += [(label,getattr(details,key,None)) for label,key in [('Estado civil do cliente','customer_marital_status'),('Profissão do cliente','customer_occupation')]]
 return [name for name,value in required if value is None or (isinstance(value,str) and not value.strip())]

@app.get('/admin/deployment-readiness')
def deployment_readiness(u:User=Depends(actor)):
 """Configuration diagnostics only; never return secrets or customer data."""
 if u.role!='admin': raise HTTPException(403,'Apenas administrador')
 production=os.getenv('APP_ENV','development').lower()=='production'
 template=pathlib.Path(__file__).parent/'contract_template.txt'
 issues=contract_template_issues(template.read_text(encoding='utf-8')) if template.exists() else None
 checks={
  'jwt_secret_configured':len(SECRET)>=32 and not SECRET.startswith('COLOQUE_'),
  'database_postgresql':engine.dialect.name=='postgresql',
  'private_r2_configured':all(os.getenv(k) for k in ('R2_BUCKET','R2_ENDPOINT','R2_ACCESS_KEY_ID','R2_SECRET_ACCESS_KEY')),
  'cors_origins_explicit':bool(os.getenv('CORS_ORIGINS')) and '*' not in os.getenv('CORS_ORIGINS',''),
  'contract_template_present':template.is_file(),
  'contract_template_placeholders_resolved':bool(issues and issues['ready_for_signature']),
 }
 return {'environment':'production' if production else 'development',
         'checks':checks,'configuration_ready':all(checks.values()),
         'legal_template_ready':checks['contract_template_placeholders_resolved'],
         'legal_review_required':True,
         'note':'Diagnóstico estático: não testa conectividade R2, compilação do frontend nem revisão jurídica.'}

@app.put('/contracts/{contract_id}/legal-details')
def update_legal_details(contract_id:str,b:LegalDetailsIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 contract=scoped(s,Contract,contract_id,u)
 if contract.status not in ('draft','active'): raise HTTPException(409,'Contrato encerrado')
 details=s.scalar(select(ContractLegalDetails).where(ContractLegalDetails.contract_id==contract_id,ContractLegalDetails.tenant_id==u.tenant_id))
 if not details:
  details=ContractLegalDetails(contract_id=contract_id,tenant_id=u.tenant_id)
  s.add(details)
 if contract.status=='draft': details.template_version=2
 for key,value in b.model_dump().items(): setattr(details,key,value)
 audit(s,u,'contract.legal_details_updated',contract_id)
 s.commit()
 return {'saved':True,'contract_id':contract_id}

@app.get('/contracts/{contract_id}/legal-details')
def get_legal_details(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 contract=scoped(s,Contract,contract_id,u)
 details=s.scalar(select(ContractLegalDetails).where(ContractLegalDetails.contract_id==contract_id,ContractLegalDetails.tenant_id==u.tenant_id))
 saved=details is not None
 details=effective_legal_details(s,contract,details)
 return {'saved':saved,'contract_id':contract_id,
  'customer_instagram':details.customer_instagram or '',
  'guarantor_instagram':details.guarantor_instagram or '',
  'guarantor_marital_status':details.guarantor_marital_status or '',
  'device_condition':details.device_condition or '',
  'entry_payment_method':details.entry_payment_method or '',
  'customer_postal_code':details.customer_postal_code,
  'customer_marital_status':details.customer_marital_status,
  'customer_occupation':details.customer_occupation,
  'guarantor_postal_code':details.guarantor_postal_code,
  'activation_fee_cents':details.activation_fee_cents,
  'contract_date':details.contract_date.isoformat() if details.contract_date else '',
  'contract_end_date':details.contract_end_date.isoformat() if details.contract_end_date else '',
  'inspection_date':details.inspection_date.isoformat() if details.inspection_date else ''}

@app.get('/contracts/{contract_id}/legal-readiness')
def legal_readiness(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Acesso restrito')
 template=pathlib.Path(__file__).parent/'contract_modelo_aprovado.pdf'
 if not template.is_file(): raise HTTPException(503,'Modelo PDF aprovado não instalado')
 issues={'unresolved_tokens':[],'legacy_placeholders':[]}
 contract=scoped(s,Contract,contract_id,u)
 customer=scoped(s,Customer,contract.customer_id,u)
 guarantor=scoped(s,Customer,contract.guarantor_id,u) if contract.guarantor_id else None
 device=scoped(s,Device,contract.device_id,u)
 details=s.scalar(select(ContractLegalDetails).where(ContractLegalDetails.contract_id==contract_id,ContractLegalDetails.tenant_id==u.tenant_id))
 details=effective_legal_details(s,contract,details)
 missing=missing_legal_data(contract,customer,guarantor,device,details)
 return {**issues,'missing_contract_data':missing,
         'ready_for_signature':False, # A software check never replaces legal review.
         'legal_review_required':True,'template_validation_only':True}


def render_legal_preview(raw, contract, customer, guarantor, device, details=None):
 """Render the ORIGINAL legal text as a review copy, exposing all missing fields.
 Never infer absent personal/legal facts or silently alter clauses.
 """
 values={
  'CLIENTE_NOME':customer.name,'CLIENTE_CPF':customer.cpf,
  'CLIENTE_ENDERECO':customer.address,'CLIENTE_TELEFONE':customer.phone,
  'CLIENTE_EMAIL':customer.email,
  'FIADOR_NOME':guarantor.name if guarantor else '',
  'FIADOR_CPF':guarantor.cpf if guarantor else '',
  'FIADOR_ENDERECO':guarantor.address if guarantor else '',
  'APARELHO_MODELO':device.model,'APARELHO_CAPACIDADE':device.capacity,
  'APARELHO_COR':device.color,'APARELHO_IMEI':device.imei,
  'PRAZO_MESES':str(contract.installments_count),
  'ENTRADA':f'{contract.entry_cents/100:.2f}',
  'PARCELAS':str(contract.installments_count),
  'PARCELA_VALOR':f'{contract.installment_cents/100:.2f}',
  'VALOR_RESIDUAL':f'{contract.residual_cents/100:.2f}',
  'PRIMEIRO_VENCIMENTO':contract.first_due.strftime('%d/%m/%Y') if contract.first_due else '',
  'DATA_CONTRATO':details.contract_date.strftime('%d/%m/%Y') if details and details.contract_date else '',
  'CLIENTE_CEP':details.customer_postal_code if details else '',
  'CLIENTE_ESTADO_CIVIL':details.customer_marital_status if details else '',
  'CLIENTE_PROFISSAO':details.customer_occupation if details else '',
  'FIADOR_CEP':details.guarantor_postal_code if details else '',
  'TAXA_ATIVACAO':f'{details.activation_fee_cents/100:.2f}' if details and details.activation_fee_cents is not None else '',
  'DATA_TERMINO':details.contract_end_date.strftime('%d/%m/%Y') if details and details.contract_end_date else '',
  'DATA_VISTORIA':details.inspection_date.strftime('%d/%m/%Y') if details and details.inspection_date else '',
 }
 missing=[]
 def replace_token(match):
  key=match.group(1)
  value=values.get(key,'')
  if not str(value).strip():
   missing.append(key)
   return '[PENDENTE: '+key+']'
  return str(value)
 raw=re.sub(r'\{\{([A-Z_]+)\}\}',replace_token,raw)
 # Existing legacy placeholders are NOT assigned to a guessed field.
 # They remain explicitly flagged for manual review.
 def replace_legacy(match):
  missing.append('CAMPO_GENERICO_ORIGINAL')
  return '[PENDENTE: CAMPO ORIGINAL]'
 raw=re.sub(r'X{4,}',replace_legacy,raw)
 if 'XX-DATA-VISTORIA' in raw:
  missing.append('DATA_VISTORIA')
  raw=raw.replace('XX-DATA-VISTORIA','[PENDENTE: DATA_VISTORIA]')
 return raw,sorted(set(missing))

INSPECTION_LABELS = {
 'screen':'Tela', 'touch':'Toque', 'cameras':'Câmeras',
 'speakers':'Alto-falantes', 'microphone':'Microfone', 'buttons':'Botões',
 'charging':'Carregamento', 'wifi':'Wi-Fi', 'bluetooth':'Bluetooth',
 'face_id':'Face ID', 'battery':'Bateria', 'body':'Conservação externa',
 'imei_verified':'IMEI conferido',
}
INSPECTION_STATUSES = {'ok':'Conforme', 'issue':'Com ressalva', 'not_tested':'Não testado'}

def inspection_pdf_appendix(inspection):
 """A supplementary report, not a replacement for the original Annex I."""
 if inspection is None:
  return ['VISTORIA DIGITAL NÃO REGISTRADA — conferir Anexo I manualmente.']
 checks=json.loads(inspection.checks_json)
 rows=['RELATÓRIO COMPLEMENTAR DA VISTORIA DIGITAL',
       'Este relatório complementa o Anexo I original e não substitui assinaturas ou campos de vistoria não registrados.']
 for key in INSPECTION_FIELDS:
  rows.append(f'{INSPECTION_LABELS[key]}: {INSPECTION_STATUSES.get(checks.get(key), "Sem registro")}')
 rows.extend(['Acessórios: '+(inspection.accessories or 'Não informados'),
              'Observações: '+(inspection.observations or 'Nenhuma registrada'),
              'Registrado em: '+inspection.inspected_at.strftime('%d/%m/%Y %H:%M UTC')])
 return rows

def add_inspection_to_review_text(raw,inspection):
 """Preserve every original contract clause and append a clearly identified report."""
 return raw + '\n[[PAGE_BREAK]]\n' + '\n'.join(inspection_pdf_appendix(inspection))

@app.get('/contracts/{contract_id}/review-copy.pdf')
def contract_review_copy(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 """Watermarked complete-text review PDF; NEVER a signed or final contract."""
 if u.role not in ('admin','staff'): raise HTTPException(403,'Acesso restrito')
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak
 from reportlab.lib.styles import ParagraphStyle
 from reportlab.lib.pagesizes import A4
 from reportlab.lib import colors
 from xml.sax.saxutils import escape
 c=scoped(s,Contract,contract_id,u)
 customer=scoped(s,Customer,c.customer_id,u)
 guarantor=scoped(s,Customer,c.guarantor_id,u) if c.guarantor_id else None
 device=scoped(s,Device,c.device_id,u)
 template=pathlib.Path(__file__).parent/'contract_template.txt'
 if not template.is_file(): raise HTTPException(503,'Modelo contratual não instalado')
 details=s.scalar(select(ContractLegalDetails).where(ContractLegalDetails.contract_id==c.id,ContractLegalDetails.tenant_id==u.tenant_id))
 raw,missing=render_legal_preview(template.read_text(encoding='utf-8'),c,customer,guarantor,device,details)
 inspection=s.scalar(select(DeviceInspection).where(DeviceInspection.contract_id==c.id,DeviceInspection.tenant_id==u.tenant_id))
 raw=add_inspection_to_review_text(raw,inspection)
 out=io.BytesIO()
 doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=45,rightMargin=45,topMargin=60,bottomMargin=55)
 title=ParagraphStyle('review-title',fontName='Helvetica-Bold',fontSize=10,leading=14,spaceAfter=10)
 body=ParagraphStyle('review-body',fontName='Helvetica',fontSize=8,leading=11,spaceAfter=5)
 warn=ParagraphStyle('review-warn',parent=body,textColor=colors.HexColor('#991b1b'))
 story=[Paragraph('CÓPIA PARA CONFERÊNCIA — NÃO ASSINAR',title),
        Paragraph('Texto integral do modelo original, sem aprovação jurídica. Campos pendentes: '+escape(', '.join(missing) or 'nenhum marcador detectado')+'.',warn),Spacer(1,12)]
 for line in raw.splitlines():
  line=line.strip()
  if line=='[[PAGE_BREAK]]': story.append(PageBreak());continue
  if not line: story.append(Spacer(1,5));continue
  story.append(Paragraph(escape(line),title if line.startswith(('CLÁUSULA','ANEXO I','CONTRATO DE LOCAÇÃO')) else body))
 def stamp(canvas,doc):
  canvas.saveState()
  canvas.setFont('Helvetica-Bold',9);canvas.setFillColor(colors.HexColor('#991b1b'))
  canvas.drawString(45,35,'NÃO ASSINAR — CÓPIA PARA CONFERÊNCIA')
  canvas.setFont('Helvetica',8);canvas.drawRightString(550,35,f'Página {doc.page}')
  canvas.restoreState()
 doc.build(story,onFirstPage=stamp,onLaterPages=stamp)
 audit(s,u,'contract.review_copy_generated',c.id);s.commit()
 return Response(content=out.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="conferencia-{c.id}.pdf"','Cache-Control':'no-store'})

@app.get('/contracts/{contract_id}/legal-draft.pdf')
def legal_draft(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Acesso restrito')
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,KeepTogether
 from reportlab.lib.styles import ParagraphStyle
 from reportlab.lib.enums import TA_CENTER
 from reportlab.lib import colors
 from reportlab.lib.pagesizes import A4
 from xml.sax.saxutils import escape
 c=scoped(s,Contract,contract_id,u)
 customer=scoped(s,Customer,c.customer_id,u)
 guarantor=scoped(s,Customer,c.guarantor_id,u) if c.guarantor_id else None
 device=scoped(s,Device,c.device_id,u)
 details=s.scalar(select(ContractLegalDetails).where(ContractLegalDetails.contract_id==c.id,ContractLegalDetails.tenant_id==u.tenant_id))
 missing=missing_legal_data(c,customer,guarantor,device,details)
 if missing: raise HTTPException(422,{'message':'Dados contratuais obrigatórios ausentes','missing_contract_data':missing})
 template=pathlib.Path(__file__).parent/'contract_template.txt'
 if not template.exists(): raise HTTPException(503,'Modelo contratual não instalado')
 raw,unresolved=render_legal_preview(template.read_text(encoding='utf-8'),c,customer,guarantor,device,details)
 if unresolved: raise HTTPException(422,{'message':'Campos contratuais não preenchidos','fields':unresolved})
 issues=contract_template_issues(raw)
 if not issues['ready_for_signature']: raise HTTPException(422,{'message':'Marcadores não resolvidos no contrato','issues':issues})
 out=io.BytesIO();doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=46,rightMargin=46,topMargin=52,bottomMargin=46)
 title=ParagraphStyle('heading',fontName='Helvetica-Bold',fontSize=11,leading=15,spaceAfter=12)
 body=ParagraphStyle('body',fontName='Helvetica',fontSize=9,leading=13,spaceAfter=6)
 warning=ParagraphStyle('warn',parent=body,textColor=colors.HexColor('#b91c1c'))
 story=[Paragraph('MINUTA AUTOMÁTICA — REVISÃO JURÍDICA OBRIGATÓRIA',warning),Spacer(1,12)]
 for line in raw.splitlines():
  line=line.strip()
  if not line:story.append(Spacer(1,7));continue
  if line=='[[PAGE_BREAK]]':story.append(PageBreak());continue
  style=title if line.startswith(('CLÁUSULA','ANEXO I','CONTRATO DE LOCAÇÃO')) else body
  story.append(Paragraph(escape(line),style))
 def footer(canvas,doc):
  canvas.saveState();canvas.setFont('Helvetica',7);canvas.setFillColor(colors.grey)
  canvas.drawString(46,24,'CANOG — minuta não assinada; conferir campos e cláusulas antes de uso')
  canvas.drawRightString(550,24,str(doc.page));canvas.restoreState()
 doc.build(story,onFirstPage=footer,onLaterPages=footer)
 return Response(content=out.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="minuta-{c.id}.pdf"'})


# Trade-in is inventory acquisition; the negotiated allowance is NOT cash received.
class TradeIn(Base):
 __tablename__='trade_ins'
 id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
 tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
 contract_id:Mapped[str]=mapped_column(String(36),unique=True)
 device_id:Mapped[str]=mapped_column(String(36),unique=True)
 allowance_cents:Mapped[int]=mapped_column(Integer)
 created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class TradeInIn(BaseModel):
 model:str=Field(min_length=2,max_length=120)
 imei:IMEI
 cost_cents:int=Field(ge=0)
 color:str=''
 capacity:str=''

@app.post('/contracts/{contract_id}/trade-in',status_code=201)
def trade_in(contract_id:str,b:TradeInIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'):raise HTTPException(403,'Apenas administrador')
 c=scoped(s,Contract,contract_id,u)
 if c.status!='draft':raise HTTPException(409,'Troca somente em rascunho')
 if c.trade_in_cents<=0:raise HTTPException(409,'Contrato sem entrada em aparelho')
 if b.cost_cents!=c.trade_in_cents:raise HTTPException(422,'Avaliação do aparelho diferente da entrada negociada')
 if s.scalar(select(TradeIn).where(TradeIn.tenant_id==u.tenant_id,TradeIn.contract_id==c.id)):raise HTTPException(409,'Troca já cadastrada')
 if s.scalar(select(Device).where(Device.tenant_id==u.tenant_id,Device.imei==b.imei)):raise HTTPException(409,'IMEI já cadastrado')
 d=Device(tenant_id=u.tenant_id,model=b.model,imei=b.imei,cost_cents=b.cost_cents,color=b.color,capacity=b.capacity,status='available')
 s.add(d);s.flush()
 t=TradeIn(tenant_id=u.tenant_id,contract_id=c.id,device_id=d.id,allowance_cents=c.trade_in_cents)
 s.add(t);audit(s,u,'trade_in.received',c.id);s.commit()
 return {'device_id':d.id,'allowance_cents':t.allowance_cents}

class CloseIn(BaseModel):
 action:str=Field(pattern=r'^(return|acquire)$')
 residual_paid:bool=False
 transfer_signed:bool=False

@app.post('/contracts/{contract_id}/close')
def close_contract(contract_id:str,b:CloseIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'):raise HTTPException(403,'Apenas administrador')
 c=s.scalar(select(Contract).where(Contract.id==contract_id,Contract.tenant_id==u.tenant_id).with_for_update())
 if not c:raise HTTPException(404,'Contrato não encontrado')
 if c.status!='active':raise HTTPException(409,'Contrato não está ativo')
 device=s.scalar(select(Device).where(Device.id==c.device_id,Device.tenant_id==u.tenant_id).with_for_update())
 if not device:raise HTTPException(404,'Aparelho não encontrado')
 if b.action=='acquire':
  pending=s.scalar(select(Installment).where(Installment.tenant_id==u.tenant_id,Installment.contract_id==c.id,Installment.status!='paid'))
  if pending:raise HTTPException(409,'Existem parcelas não quitadas')
  if not b.residual_paid or not b.transfer_signed:raise HTTPException(409,'Confirmar valor residual e termo de transferência assinado')
  c.status='acquired';device.status='sold'
 else:
  c.status='returned';device.status='available'
 s.flush();state=device_effective_status(s,u,device)
 audit(s,u,'contract.'+c.status,c.id);s.commit()
 return {'status':c.status,'device_status':state}

@app.get('/audit')
def audit_log(u:User=Depends(actor),s:Session=Depends(db)):
 if u.role!='admin':raise HTTPException(403,'Apenas administrador')
 logs=s.scalars(select(Audit).where(Audit.tenant_id==u.tenant_id).order_by(Audit.at.desc()).limit(250)).all()
 return [{'action':a.action,'target_id':a.target_id,'at':a.at.isoformat(),'actor_id':a.actor_id} for a in logs]

@app.put('/contracts/{contract_id}/inspection')
def save_inspection(contract_id:str,b:InspectionIn,u:User=Depends(actor),s:Session=Depends(db)):
 if u.role not in ('admin','staff'): raise HTTPException(403,'Apenas administrador')
 c=scoped(s,Contract,contract_id,u)
 if c.status!='draft': raise HTTPException(409,'Vistoria só pode ser alterada em rascunhos')
 if set(b.checks)!=set(INSPECTION_FIELDS):
  raise HTTPException(422,{'message':'Preencher todos os itens da vistoria','required':INSPECTION_FIELDS})
 if any(v not in ('ok','issue','not_tested') for v in b.checks.values()):
  raise HTTPException(422,'Situação de vistoria inválida')
 if any(v=='issue' for v in b.checks.values()) and not b.observations.strip():
  raise HTTPException(422,'Descreva os problemas encontrados na vistoria')
 inspection=s.get(DeviceInspection,c.id)
 if not inspection:
  inspection=DeviceInspection(contract_id=c.id,tenant_id=u.tenant_id,inspector_id=u.id,checks_json='{}')
  s.add(inspection)
 inspection.checks_json=json.dumps(b.checks,sort_keys=True)
 inspection.observations=b.observations.strip()
 inspection.accessories=b.accessories.strip()
 inspection.inspected_at=datetime.now(timezone.utc)
 inspection.inspector_id=u.id
 audit(s,u,'contract.inspection_saved',c.id);s.commit()
 return {'saved':True,'contract_id':c.id}

@app.get('/contracts/{contract_id}/inspection')
def get_inspection(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 scoped(s,Contract,contract_id,u)
 i=s.scalar(select(DeviceInspection).where(DeviceInspection.contract_id==contract_id,DeviceInspection.tenant_id==u.tenant_id))
 if not i: return {'completed':False,'checks':{},'observations':'','accessories':''}
 checks=json.loads(i.checks_json)
 return {'completed':set(checks)==set(INSPECTION_FIELDS) and all(v in ('ok','issue','not_tested') for v in checks.values()),
         'checks':checks,'observations':i.observations,'accessories':i.accessories,
         'inspected_at':i.inspected_at.isoformat(),'inspector_id':i.inspector_id}

@app.get('/contracts/{contract_id}/checklist')
def checklist(contract_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 c=scoped(s,Contract,contract_id,u)
 docs=s.scalars(select(Document).where(Document.tenant_id==u.tenant_id,Document.contract_id==c.id)).all()
 # The most recent upload for each category determines whether the requirement is satisfied.
 # An approved older document must not override a newer pending/rejected replacement.
 latest={}
 for d in sorted(docs,key=lambda x:(x.created_at,x.id)):
  latest[d.kind]=d
 approved={kind for kind,d in latest.items() if d.status=='approved'}
 inspection=s.scalar(select(DeviceInspection).where(DeviceInspection.contract_id==c.id,DeviceInspection.tenant_id==u.tenant_id))
 return {'inspection_completed':bool(inspection and set(json.loads(inspection.checks_json))==set(INSPECTION_FIELDS) and all(v in ('ok','issue','not_tested') for v in json.loads(inspection.checks_json).values())),'missing_documents':sorted(REQUIRED_DOCUMENTS-approved),'signed':bool(c.signed_at),'delivered':bool(c.delivered_at),'has_guarantor':bool(c.guarantor_id),'first_due_set':bool(c.first_due),'status':c.status}

# Excel inventory import. Two-step preview/confirmation; existing devices never overwritten.
def _inventory_from_excel(content:bytes):
 from openpyxl import load_workbook
 from openpyxl.utils.exceptions import InvalidFileException
 from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
 import unicodedata
 if len(content)>8_000_000: raise HTTPException(413,'Planilha maior que 8 MB')
 try:
  wb=load_workbook(io.BytesIO(content),read_only=True,data_only=True)
 except (ValueError,InvalidFileException,KeyError,EOFError) as e:
  raise HTTPException(422,'Arquivo Excel inválido') from e
 try:
  if 'ESTOQUE' not in wb.sheetnames: raise HTTPException(422,'Aba ESTOQUE não encontrada')
  ws=wb['ESTOQUE'];out=[];seen=set()
  for rownum,row in enumerate(ws.iter_rows(min_row=5,max_col=16,values_only=True),start=5):
   model,capacity,color,imei=row[1],row[2],row[4],row[6]
   if not any(row):continue
   if not model and not imei:continue
   raw_imei=str(imei or '').strip()
   imei_clean=re.sub(r'\D','',raw_imei)
   errors=[]
   if len(imei_clean)!=15:errors.append('IMEI deve conter 15 dígitos')
   if imei_clean in seen:errors.append('IMEI repetido na planilha')
   if imei_clean:seen.add(imei_clean)
   if not str(model or '').strip():errors.append('Modelo ausente')
   raw_cost=row[13] if row[13] is not None else (Decimal(str(row[8] or 0))+Decimal(str(row[9] or 0)))
   try:
    cost=Decimal(str(raw_cost))
    if not cost.is_finite() or cost<0:raise InvalidOperation()
    cents=int((cost*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
   except (InvalidOperation,ValueError,TypeError):
    cents=0;errors.append('Custo inválido')
   raw_status=str(row[15] or '').strip().upper()
   raw_status=''.join(c for c in unicodedata.normalize('NFD',raw_status) if unicodedata.category(c)!='Mn')
   status_map={'DISPONIVEL':'available','VENDIDO':'sold','VENDIDA':'sold','EM MANUTENCAO':'maintenance','MANUTENCAO':'maintenance'}
   status=status_map.get(raw_status)
   if not status:errors.append('Situação não reconhecida: '+str(row[15] or '(vazia)'))
   if len(str(model or ''))>120 or len(str(capacity or ''))>60 or len(str(color or ''))>60:errors.append('Texto excede o limite')
   out.append({'line':rownum,'model':str(model or '').strip(),'imei':imei_clean,'capacity':str(capacity or '').strip(),'color':str(color or '').strip(),'cost_cents':cents,'status':status,'errors':errors})
   if len(out)>2000:raise HTTPException(422,'Limite de 2000 aparelhos por arquivo')
  return out
 finally:wb.close()

@app.post('/imports/inventory/preview')
async def preview_inventory(file:UploadFile=File(...),u:User=Depends(actor),s:Session=Depends(db)):
 if u.role!='admin':raise HTTPException(403,'Apenas administrador')
 if not file.filename or not file.filename.lower().endswith('.xlsx'):raise HTTPException(422,'Envie arquivo .xlsx')
 data=await file.read(8_000_001)
 rows=_inventory_from_excel(data)
 existing=set(s.scalars(select(Device.imei).where(Device.tenant_id==u.tenant_id)).all())
 for r in rows:
  if r['imei'] in existing:r['errors'].append('IMEI já cadastrado no sistema')
 return {'total':len(rows),'ready':sum(not r['errors'] for r in rows),'skipped':sum(bool(r['errors']) for r in rows),'rows':rows}

@app.post('/imports/inventory/confirm')
async def confirm_inventory(file:UploadFile=File(...),u:User=Depends(actor),s:Session=Depends(db)):
 if u.role!='admin':raise HTTPException(403,'Apenas administrador')
 if not file.filename or not file.filename.lower().endswith('.xlsx'):raise HTTPException(422,'Envie arquivo .xlsx')
 rows=_inventory_from_excel(await file.read(8_000_001))
 existing=set(s.scalars(select(Device.imei).where(Device.tenant_id==u.tenant_id)).all())
 created=0;skipped=[]
 for r in rows:
  if r['imei'] in existing:r['errors'].append('IMEI já cadastrado no sistema')
  if r['errors']:
   skipped.append({'line':r['line'],'imei':r['imei'],'reason':'; '.join(r['errors'])});continue
  d=Device(tenant_id=u.tenant_id,model=r['model'],imei=r['imei'],capacity=r['capacity'],color=r['color'],cost_cents=r['cost_cents'],status=r['status'])
  s.add(d);s.flush();audit(s,u,'device.imported',d.id);existing.add(r['imei']);created+=1
 s.commit()
 return {'created':created,'skipped':len(skipped),'details':skipped}


# Historical sales migration: read-only validation stage. Does not write to database.
@app.post('/imports/history/preview')
async def preview_history(file:UploadFile=File(...),u:User=Depends(actor),s:Session=Depends(db)):
 from openpyxl import load_workbook
 from openpyxl.utils.exceptions import InvalidFileException
 from datetime import datetime,timedelta
 from decimal import Decimal,InvalidOperation
 if u.role!='admin': raise HTTPException(403,'Apenas administrador')
 if not (file.filename or '').lower().endswith('.xlsx'): raise HTTPException(422,'Envie um arquivo .xlsx')
 raw=await file.read(8_000_001)
 if len(raw)>8_000_000: raise HTTPException(413,'Planilha maior que 8 MB')
 try: wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
 except (ValueError,InvalidFileException,KeyError,EOFError) as exc: raise HTTPException(422,'Excel inválido') from exc
 try:
  if not {'VENDAS','PARCELAS'}.issubset(wb.sheetnames): raise HTTPException(422,'Abas VENDAS e PARCELAS são obrigatórias')
  devices={d.imei:d for d in s.scalars(select(Device).where(Device.tenant_id==u.tenant_id)).all()}
  customers=s.scalars(select(Customer).where(Customer.tenant_id==u.tenant_id)).all()
  existing_names={re.sub(r'\s+',' ',c.name.strip()).casefold() for c in customers}
  def number(v):
   try:
    d=Decimal(str(v if v is not None else 0))
    if not d.is_finite():raise InvalidOperation()
    return int((d*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
   except (ValueError,TypeError,InvalidOperation):return None
  def dt(v):
   if isinstance(v,datetime):return v.date().isoformat()
   if isinstance(v,date):return v.isoformat()
   try:
    n=float(v)
    if 1<=n<=100000:return (datetime(1899,12,30)+timedelta(days=n)).date().isoformat()
   except (ValueError,TypeError,OverflowError):pass
   return None
  sales=[];sale_ids=set();sale_lookup={};duplicates=[]
  for line,row in enumerate(wb['VENDAS'].iter_rows(min_row=5,max_col=18,values_only=True),5):
   if not row[0] and not row[3]:continue
   if len(sales)>=2000:raise HTTPException(422,'Limite de 2000 vendas')
   errors=[];warnings=[]
   try: sale_id=str(int(float(row[0])))
   except (ValueError,TypeError,OverflowError):sale_id='';errors.append('Número da venda inválido')
   if sale_id in sale_ids:errors.append('Número da venda repetido')
   sale_ids.add(sale_id)
   name=str(row[3] or '').strip();imei=re.sub(r'\D','',str(row[7] or ''))
   if not name:errors.append('Cliente sem nome')
   if not imei or imei not in devices:errors.append('IMEI não encontrado no estoque importado')
   if not str(row[4] or '').strip():warnings.append('Telefone ausente')
   if name and re.sub(r'\s+',' ',name).casefold() not in existing_names:warnings.append('Novo cliente: CPF pendente; conferir homônimos')
   if row[12]:warnings.append('Troca de aparelho: conferir valores e origem')
   count=number(row[13]);installment=number(row[14]);entry=number(row[10]);due=dt(row[15]);sold=dt(row[1]);
   if count is None or count<0 or count%100:errors.append('Quantidade de parcelas inválida')
   if installment is None or installment<0:errors.append('Valor da parcela inválido')
   if entry is None or entry<0:errors.append('Entrada inválida')
   if not sold:errors.append('Data da venda inválida')
   if count and count>0 and not due:errors.append('Primeiro vencimento inválido')
   item={'line':line,'sale_id':sale_id,'date':sold,'type':str(row[2] or ''),'customer':name,'phone':str(row[4] or ''),'imei':imei,'device_found':imei in devices,'installments_count':count//100 if count is not None else None,'installment_cents':installment,'entry_cents':entry,'first_due':due,'errors':errors,'warnings':warnings}
   sales.append(item)
   if sale_id and sale_id not in sale_lookup:sale_lookup[sale_id]=item
  installments=[];seen=set()
  for line,row in enumerate(wb['PARCELAS'].iter_rows(min_row=5,max_col=15,values_only=True),5):
   if row[0] is None and row[1] is None:continue
   if len(installments)>=12000:raise HTTPException(422,'Limite de 12000 parcelas')
   errors=[];warnings=[]
   try: sid=str(int(float(row[0])));n=int(float(row[1]))
   except (ValueError,TypeError,OverflowError):sid='';n=0;errors.append('Identificação da parcela inválida')
   if (sid,n) in seen:errors.append('Parcela duplicada na planilha')
   seen.add((sid,n))
   if sid not in sale_lookup:errors.append('Venda não encontrada')
   amount=number(row[5]);paid=number(row[7]);due=dt(row[4]);paid_at=dt(row[6]);
   if amount is None or amount<=0:errors.append('Valor da parcela inválido')
   if paid is None or paid<0:errors.append('Valor pago inválido')
   if not due:errors.append('Vencimento inválido')
   if paid and not paid_at:warnings.append('Pagamento sem data')
   if amount is not None and paid is not None and paid>amount:warnings.append('Pagamento acima do valor nominal; conferir excedente')
   if amount and paid and 0<paid<amount:warnings.append('Pagamento parcial: requer histórico de recebimentos')
   installments.append({'line':line,'sale_id':sid,'number':n,'due':due,'amount_cents':amount,'paid_cents':paid,'paid_at':paid_at,'payment_method':str(row[8] or ''),'spreadsheet_status':str(row[9] or ''),'errors':errors,'warnings':warnings})
  # Projeção conservadora: usa condições da venda, sem presumir quitação.
  # Parcelas efetivamente lançadas na aba PARCELAS prevalecem sobre projeções.
  from calendar import monthrange
  recorded={(p['sale_id'],p['number']):p for p in installments if not p['errors']}
  projected=[];projection_warnings=[]
  for sale in sales:
   if sale['errors']:continue
   count=sale['installments_count'] or 0
   if count>60:
    projection_warnings.append('Venda '+sale['sale_id']+': quantidade acima de 60; confira antes de importar')
    continue
   if count==0:continue
   if not sale['first_due'] or sale['installment_cents'] is None:continue
   first=date.fromisoformat(sale['first_due'])
   for n in range(1,count+1):
    month_idx=(first.month-1)+(n-1)
    year=first.year+month_idx//12;month=month_idx%12+1
    due=date(year,month,min(first.day,monthrange(year,month)[1])).isoformat()
    rec=recorded.get((sale['sale_id'],n))
    amount=rec['amount_cents'] if rec else sale['installment_cents']
    paid=rec['paid_cents'] if rec else 0
    if amount is None or amount<0:continue
    applied=min(paid or 0,amount)
    projected.append({'sale_id':sale['sale_id'],'number':n,'due':rec['due'] if rec else due,
      'amount_cents':amount,'paid_cents':paid or 0,'open_cents':amount-applied,
      'excess_cents':max(0,(paid or 0)-amount),'source':'planilha' if rec else 'projetada',
      'payment_known':bool(rec),'customer':sale['customer']})
  projected_keys={(p['sale_id'],p['number']) for p in projected}
  for rec in installments:
   if not rec['errors'] and (rec['sale_id'],rec['number']) not in projected_keys:
    projection_warnings.append('Venda '+rec['sale_id']+', parcela '+str(rec['number'])+': lançamento fora da sequência projetada')
  now_date=date.today().isoformat()
  projected_overdue=sum(p['open_cents'] for p in projected if p['due']<now_date)
  projected_future=sum(p['open_cents'] for p in projected if p['due']>=now_date)
  return {'read_only':True,'sales_total':len(sales),'installments_total':len(installments),'sales_with_errors':sum(bool(x['errors']) for x in sales),'installments_with_errors':sum(bool(x['errors']) for x in installments),'partial_payments':sum(bool(x['amount_cents'] and x['paid_cents'] and 0<x['paid_cents']<x['amount_cents']) for x in installments),'projected_total':len(projected),'projected_missing':sum(p['source']=='projetada' for p in projected),'projected_overdue_cents':projected_overdue,'projected_future_cents':projected_future,'projected_excess_cents':sum(p['excess_cents'] for p in projected),'projection_warnings':projection_warnings,'projected_installments':projected,'sales':sales,'installments':installments,'notice':'Prévia apenas. Nenhum cliente, venda, contrato, parcela ou pagamento foi gravado.'}
 finally:wb.close()


@app.post('/imports/history/confirm')
async def confirm_history(file:UploadFile=File(...),u:User=Depends(actor),s:Session=Depends(db)):
 if u.role!='admin':raise HTTPException(403,'Apenas administrador')
 # Reuse exactly the same parsing and validation as the preview.
 report=await preview_history(file,u,s)
 if report['sales_with_errors'] or report['installments_with_errors'] or report['projection_warnings']:
  raise HTTPException(422,'A planilha contém pendências impeditivas. Corrija antes de importar.')
 if report['projected_total']==0:raise HTTPException(422,'Nenhuma parcela prevista')
 sale_map={x['sale_id']:x for x in report['sales']}
 existing={x.sale_number for x in s.scalars(select(HistoricalSale).where(HistoricalSale.tenant_id==u.tenant_id)).all()}
 new_sales=[x for x in report['sales'] if x['sale_id'] not in existing]
 if not new_sales:return {'created_sales':0,'created_installments':0,'skipped_sales':len(report['sales']),'message':'Vendas já importadas; nenhuma duplicação.'}
 devices={x.imei:x for x in s.scalars(select(Device).where(Device.tenant_id==u.tenant_id)).all()}
 customers=s.scalars(select(Customer).where(Customer.tenant_id==u.tenant_id)).all()
 def norm(v):return re.sub(r'\s+',' ',(v or '').strip()).casefold()
 # Name-only matches are unsafe: only reuse unambiguous existing records.
 names={}
 for c in customers:names.setdefault(norm(c.name),[]).append(c)
 new_ids={x['sale_id'] for x in new_sales}
 for x in new_sales:
  if x['imei'] not in devices:raise HTTPException(409,'IMEI não encontrado: '+x['imei'])
  if len(names.get(norm(x['customer']),[]))>1:raise HTTPException(409,'Clientes homônimos: '+x['customer'])
  if device_effective_status(s,u,devices[x['imei']]) not in ('available','rented','sold'):
   raise HTTPException(409,'Situação do aparelho incompatível: '+x['imei'])
  other=s.scalar(select(Contract).where(Contract.tenant_id==u.tenant_id,Contract.device_id==devices[x['imei']].id))
  if other:raise HTTPException(409,'Aparelho já vinculado a outro contrato: '+x['imei'])
  if (x['installments_count'] or 0)>60:raise HTTPException(422,'Limite de parcelas excedido')
 # Single transaction; no commit until everything is ready.
 created_installments=0
 try:
  for x in new_sales:
   key=norm(x['customer']); matches=names.get(key,[])
   if matches:customer=matches[0]
   else:
    customer=Customer(tenant_id=u.tenant_id,name=x['customer'],cpf=None,phone=x['phone'] or '',email='',address='')
    s.add(customer);s.flush();names[key]=[customer]
   dev=devices[x['imei']]
   first=datetime.fromisoformat(x['first_due']).replace(tzinfo=timezone.utc) if x['first_due'] else None
   c=Contract(tenant_id=u.tenant_id,customer_id=customer.id,device_id=dev.id,status='active',
    installments_count=x['installments_count'] or 0,installment_cents=x['installment_cents'] or 0,
    entry_cents=x['entry_cents'] or 0,first_due=first)
   s.add(c);s.flush()
   s.add(HistoricalSale(tenant_id=u.tenant_id,sale_number=x['sale_id'],contract_id=c.id))
   dev.status='rented'
   for r in report['projected_installments']:
    if r['sale_id']!=x['sale_id']:continue
    paid=r['paid_cents']; nominal=r['amount_cents']; outstanding=r['open_cents']
    # The installment amount reflects remaining balance; receipts preserve known payments.
    inst=Installment(tenant_id=u.tenant_id,contract_id=c.id,number=r['number'],
      amount_cents=nominal if outstanding==0 else outstanding,
      due_at=datetime.fromisoformat(r['due']).replace(tzinfo=timezone.utc),
      status='paid' if outstanding==0 else 'pending',
      paid_at=datetime.now(timezone.utc) if outstanding==0 else None)
    s.add(inst);s.flush();created_installments+=1
    if paid:
     s.add(HistoricalReceipt(tenant_id=u.tenant_id,installment_id=inst.id,
       amount_cents=paid,excess_cents=r['excess_cents']))
   audit(s,u,'historical.sale.imported',c.id)
  s.commit()
 except Exception:
  s.rollback();raise
 return {'created_sales':len(new_sales),'created_installments':created_installments,
         'skipped_sales':len(existing & set(sale_map)),'message':'Importação concluída.'}

# New modules use the same authenticated tenant and database.
from operations import install as install_operations
RepairOrder=install_operations(app, Base, engine, db, actor, User, audit, write_private, read_private, file_signature_ok, permissions_for, CONSOLIDATED_OPERATIONS, Device, device_rows)

# Temporary technical reset: disabled unless explicitly enabled in Render.
class OperationalResetIn(BaseModel):
 password: str = Field(min_length=1,max_length=512)
 confirmation: str

def reset_allowed(u):
 return u.role=='admin' and bool(os.getenv('CANOG_RESET_ADMIN_EMAIL','').strip()) and u.email.lower()==os.getenv('CANOG_RESET_ADMIN_EMAIL','').strip().lower()

@app.get('/technical/reset-status')
def reset_status(u:User=Depends(actor)):
 return {'enabled':reset_allowed(u)}

@app.post('/technical/reset-operational')
def reset_operational(body:OperationalResetIn,u:User=Depends(actor),s:Session=Depends(db)):
 from sqlalchemy import delete, inspect
 if not reset_allowed(u): raise HTTPException(403,'Limpeza técnica não autorizada')
 if not pw_verify(body.password,u.password_hash): raise HTTPException(403,'Senha incorreta')
 if body.confirmation!='APAGAR REGISTROS': raise HTTPException(400,'Confirmação incorreta')
 tenant=u.tenant_id
 names=['direct_sale_payments','direct_sales','person_documents','retail_movements','retail_orders','retail_products','collection_events','historical_receipts','historical_sales','documents','device_inspections','contract_legal_details','trade_ins','installments','portal_credentials','person_roles','contracts','devices','customers']
 tables=Base.metadata.tables
 actual=set(inspect(engine).get_table_names())
 if not set(names).issubset(actual) or actual-set(tables)-{'alembic_version'}:
  raise HTTPException(409,'Estrutura do banco diferente da esperada; limpeza cancelada')
 counts={}
 try:
  for name in names:
   t=tables[name]
   condition=t.c.customer_id.in_(select(Customer.id).where(Customer.tenant_id==tenant)) if name=='person_roles' else t.c.tenant_id==tenant
   counts[name]=s.execute(delete(t).where(condition)).rowcount
  audit(s,u,'technical.operational_reset',tenant)
  s.commit()
 except Exception:
  s.rollback()
  raise HTTPException(409,'Limpeza cancelada; nenhuma exclusão confirmada')
 return {'deleted':counts,'total':sum(counts.values())}

class StaffIn(BaseModel):
 name:str=Field(min_length=2,max_length=160)
 email:str=Field(min_length=3,max_length=200)
 password:str=Field(default='',max_length=512)
 enabled:bool=True
 permissions:list[str]=Field(default_factory=list,max_length=13)

def staff_view(u,a):
 return {'id':u.id,'email':u.email,'name':a.name,'enabled':a.enabled,'permissions':sorted(normalize_permissions(json.loads(a.permissions)))}

@app.get('/auth/me')
def auth_me(u:User=Depends(actor),s:Session=Depends(db)):
 a=s.get(StaffAccess,u.id) if u.role=='staff' else None
 return {'role':u.role,'email':u.email,'permissions':sorted(normalize_permissions(json.loads(a.permissions))) if a else sorted(MODULES)}

def require_manager(u):
 if u.role!='admin': raise HTTPException(403,'Apenas administrador')

@app.get('/users')
def list_staff(u:User=Depends(actor),s:Session=Depends(db)):
 require_manager(u)
 return [staff_view(x,a) for x,a in s.execute(select(User,StaffAccess).join(StaffAccess,StaffAccess.user_id==User.id).where(User.tenant_id==u.tenant_id,User.role=='staff'))]

def save_staff(b,u,s,identifier=None):
 require_manager(u)
 email=b.email.strip().lower(); name=b.name.strip(); perms=set(b.permissions)
 if len(name)<2 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not perms<=(MODULES|{'operations'}): raise HTTPException(422,'Dados inválidos')
 perms=normalize_permissions(perms)
 if (not identifier or b.password) and len(b.password)<12: raise HTTPException(422,'Senha deve ter pelo menos 12 caracteres')
 other=s.scalar(select(User).where(User.email==email))
 if other and other.id!=identifier: raise HTTPException(409,'E-mail já cadastrado')
 if identifier:
  x=s.get(User,identifier); a=s.get(StaffAccess,identifier)
  if not x or x.tenant_id!=u.tenant_id or x.role!='staff' or not a: raise HTTPException(404,'Funcionário não encontrado')
  x.email=email; a.revision+=1
  if b.password: x.password_hash=pw_hash(b.password)
 else:
  x=User(tenant_id=u.tenant_id,email=email,password_hash=pw_hash(b.password),role='staff');s.add(x);s.flush();a=StaffAccess(user_id=x.id,name=name);s.add(a)
 a.name=name;a.enabled=b.enabled;a.permissions=json.dumps(sorted(perms));audit(s,u,'staff.updated' if identifier else 'staff.created',x.id);s.commit();return staff_view(x,a)

@app.post('/users',status_code=201)
def create_staff(b:StaffIn,u:User=Depends(actor),s:Session=Depends(db)): return save_staff(b,u,s)
@app.put('/users/{identifier}')
def update_staff(identifier:str,b:StaffIn,u:User=Depends(actor),s:Session=Depends(db)): return save_staff(b,u,s,identifier)


PERSON_DOCUMENT_KINDS={'video','identity','residence','income'}
@app.get('/customers/{customer_id}/documents')
def person_documents(customer_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 scoped(s,Customer,customer_id,u)
 return [{'id':d.id,'kind':d.kind,'filename':d.filename,'mime':d.mime} for d in s.scalars(select(PersonDocument).where(PersonDocument.tenant_id==u.tenant_id,PersonDocument.customer_id==customer_id)).all()]

@app.post('/customers/{customer_id}/documents')
async def save_person_document(customer_id:str,kind:str=Form(...),file:UploadFile=File(...),u:User=Depends(actor),s:Session=Depends(db)):
 scoped(s,Customer,customer_id,u)
 if kind not in PERSON_DOCUMENT_KINDS: raise HTTPException(422,'Categoria inválida')
 if file.content_type not in ALLOWED or (kind=='video') != (file.content_type in ('video/mp4','video/quicktime')): raise HTTPException(415,'Formato não permitido para esta categoria')
 raw=await file.read(MAX_UPLOAD+1)
 if len(raw)>MAX_UPLOAD: raise HTTPException(413,'Arquivo acima do limite de 30 MB')
 if not file_signature_ok(raw,file.content_type): raise HTTPException(415,'Conteúdo incompatível com o formato')
 s.scalar(select(Customer).where(Customer.id==customer_id,Customer.tenant_id==u.tenant_id).with_for_update())
 suffix={'application/pdf':'.pdf','image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp','video/mp4':'.mp4','video/quicktime':'.mov'}[file.content_type]
 path=write_private(u.tenant_id,raw,suffix)
 d=s.scalar(select(PersonDocument).where(PersonDocument.customer_id==customer_id,PersonDocument.tenant_id==u.tenant_id,PersonDocument.kind==kind))
 if not d:
  d=PersonDocument(tenant_id=u.tenant_id,customer_id=customer_id,kind=kind);s.add(d)
 d.path=path;d.filename=(file.filename or 'arquivo')[:200];d.mime=file.content_type;d.created_at=datetime.now(timezone.utc)
 s.flush();audit(s,u,'person.document_saved',d.id);s.commit();return {'id':d.id}

@app.get('/customers/{customer_id}/documents/{document_id}')
def get_person_document(customer_id:str,document_id:str,u:User=Depends(actor),s:Session=Depends(db)):
 d=scoped(s,PersonDocument,document_id,u)
 if d.customer_id!=customer_id: raise HTTPException(404,'Documento não encontrado')
 return Response(content=read_private(d.path),media_type=d.mime,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Disposition':'attachment'})
