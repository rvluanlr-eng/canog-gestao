"""Tenant-scoped retail and repair operations; amounts in integer cents."""
from sqlalchemy import Column, String, Integer, Text, ForeignKey, select, UniqueConstraint
from pydantic import BaseModel, Field
from fastapi import Depends, HTTPException
from datetime import datetime, timezone
import uuid, json

def install(app, Base, engine, db, actor, User, audit):
 def uid(): return str(uuid.uuid4())
 class Product(Base):
  __tablename__='retail_products'
  id=Column(String(36),primary_key=True,default=uid)
  tenant_id=Column(String(36),ForeignKey('tenants.id'),nullable=False,index=True)
  name=Column(String(160),nullable=False); sku=Column(String(80),nullable=False)
  category=Column(String(80)); supplier=Column(String(160)); brand=Column(String(80)); compatibility=Column(String(160)); location=Column(String(80))
  cost=Column(Integer,nullable=False); price=Column(Integer,nullable=False); stock=Column(Integer,nullable=False,default=0); minimum=Column(Integer,nullable=False)
  __table_args__=(UniqueConstraint('tenant_id','sku'),)
 class Entry(Base):
  __tablename__='retail_movements'
  id=Column(String(36),primary_key=True,default=uid); tenant_id=Column(String(36),index=True,nullable=False)
  product_id=Column(String(36),nullable=False); quantity=Column(Integer,nullable=False); reason=Column(String(80)); reference=Column(String(36)); created=Column(String(40))
 class Order(Base):
  __tablename__='retail_orders'
  id=Column(String(36),primary_key=True,default=uid); tenant_id=Column(String(36),index=True,nullable=False)
  kind=Column(String(20)); status=Column(String(40)); customer=Column(String(160)); phone=Column(String(40)); device=Column(String(160)); details=Column(Text); diagnosis=Column(Text); technician=Column(String(160)); deadline=Column(String(40)); warranty=Column(String(160)); items=Column(Text); labor=Column(Integer); discount=Column(Integer); total=Column(Integer); cost=Column(Integer); payment=Column(String(40)); created=Column(String(40)); paid_at=Column(String(40)); reason=Column(Text)
 class ProductIn(BaseModel):
  name:str=Field(min_length=1,max_length=160); sku:str=Field(min_length=1,max_length=80); category:str=''; supplier:str=''; brand:str=''; compatibility:str=''; location:str=''; cost:int=Field(ge=0,le=100000000); price:int=Field(ge=0,le=100000000); minimum:int=Field(ge=0,le=100000)
 class StockIn(BaseModel):
  quantity:int=Field(ge=-100000,le=100000); reason:str=Field(min_length=1,max_length=80)
 class Line(BaseModel):
  product_id:str; quantity:int=Field(gt=0,le=1000)
 class OrderIn(BaseModel):
  customer:str=''; phone:str=''; device:str=''; details:str=''; diagnosis:str=''; technician:str=''; deadline:str=''; warranty:str=''; items:list[Line]=Field(default_factory=list,max_length=100); labor:int=Field(default=0,ge=0,le=100000000); discount:int=Field(default=0,ge=0,le=100000000)
 class Action(BaseModel):
  status:str; payment:str=''; reason:str=''
 def now(): return datetime.now(timezone.utc).isoformat()
 def rows(s,cls,u): return s.scalars(select(cls).where(cls.tenant_id==u.tenant_id)).all()
 def get(s,cls,u,id,lock=False):
  q=select(cls).where(cls.id==id,cls.tenant_id==u.tenant_id)
  x=s.scalar(q.with_for_update() if lock else q)
  if not x: raise HTTPException(404,'Registro não encontrado')
  return x
 def dump(x): return {c.name:getattr(x,c.name) for c in x.__table__.columns if c.name!='tenant_id'}
 def move(s,u,p,n,reason,ref=None):
  if not n or p.stock+n<0: raise HTTPException(422,'Movimentação inválida ou estoque insuficiente: '+p.name)
  p.stock+=n; s.add(Entry(tenant_id=u.tenant_id,product_id=p.id,quantity=n,reason=reason,reference=ref,created=now()))
 @app.on_event('startup')
 def tables(): Base.metadata.create_all(engine,tables=[Product.__table__,Entry.__table__,Order.__table__])
 @app.get('/operations')
 def listing(u:User=Depends(actor),s=Depends(db)):
  return {'products':[dump(x) for x in rows(s,Product,u)],'orders':[dump(x) for x in rows(s,Order,u)],'movements':[dump(x) for x in rows(s,Entry,u)]}
 @app.post('/operations/products')
 def product(b:ProductIn,u:User=Depends(actor),s=Depends(db)):
  if s.scalar(select(Product).where(Product.tenant_id==u.tenant_id,Product.sku==b.sku)): raise HTTPException(409,'Código já cadastrado')
  x=Product(tenant_id=u.tenant_id,**b.model_dump()); s.add(x); s.flush(); audit(s,u,'retail_product',x.id); s.commit(); return dump(x)
 @app.put('/operations/products/{id}')
 def edit_product(id:str,b:ProductIn,u:User=Depends(actor),s=Depends(db)):
  x=get(s,Product,u,id,True)
  if s.scalar(select(Product).where(Product.tenant_id==u.tenant_id,Product.sku==b.sku,Product.id!=id)): raise HTTPException(409,'Código já cadastrado')
  for k,v in b.model_dump().items(): setattr(x,k,v)
  audit(s,u,'retail_product_edit',id); s.commit(); return dump(x)
 @app.post('/operations/products/{id}/stock')
 def stock(id:str,b:StockIn,u:User=Depends(actor),s=Depends(db)):
  x=get(s,Product,u,id,True); move(s,u,x,b.quantity,b.reason); audit(s,u,'retail_stock',id); s.commit(); return dump(x)
 def quote(s,u,b,x):
  lines=[]; counts={}
  for l in b.items: counts[l.product_id]=counts.get(l.product_id,0)+l.quantity
  for id,n in sorted(counts.items()):
   p=get(s,Product,u,id); lines.append(dict(product_id=id,name=p.name,quantity=n,price=p.price,cost=p.cost))
  total=sum(l['price']*l['quantity'] for l in lines)+b.labor-b.discount
  if total<0: raise HTTPException(422,'Desconto superior ao total')
  for k,v in b.model_dump(exclude={'items'}).items(): setattr(x,k,v)
  x.items=json.dumps(lines,ensure_ascii=False); x.total=total; x.cost=sum(l['cost']*l['quantity'] for l in lines)
 @app.post('/operations/orders/{kind}')
 def order(kind:str,b:OrderIn,u:User=Depends(actor),s=Depends(db)):
  if kind not in ('sale','repair') or (kind=='sale' and (not b.items or b.labor)) or (kind=='repair' and not (b.customer.strip() and b.device.strip())): raise HTTPException(422,'Dados da operação incompletos')
  x=Order(tenant_id=u.tenant_id,kind=kind,status='draft' if kind=='sale' else 'received',created=now()); quote(s,u,b,x); s.add(x); s.flush(); audit(s,u,'retail_order',x.id); s.commit(); return dump(x)
 @app.put('/operations/orders/{id}')
 def edit_order(id:str,b:OrderIn,u:User=Depends(actor),s=Depends(db)):
  x=get(s,Order,u,id,True)
  if x.status not in ('draft','received','diagnosis','approval','waiting_parts'): raise HTTPException(409,'Orçamento bloqueado nesta etapa')
  if x.kind=='sale' and (not b.items or b.labor): raise HTTPException(422,'Venda inválida')
  quote(s,u,b,x); audit(s,u,'retail_order_edit',id); s.commit(); return dump(x)
 @app.post('/operations/orders/{id}/action')
 def action(id:str,b:Action,u:User=Depends(actor),s=Depends(db)):
  x=get(s,Order,u,id,True); old=x.status; new=b.status
  transitions={'draft':['paid','cancelled'],'received':['diagnosis','cancelled'],'diagnosis':['approval','cancelled'],'approval':['waiting_parts','repairing','cancelled'],'waiting_parts':['repairing','cancelled'],'repairing':['testing'],'testing':['ready','repairing'],'ready':['paid'],'paid':['refunded'] if x.kind=='sale' else []}
  if new not in transitions.get(old,[]): raise HTTPException(409,'Transição não permitida')
  if new in ('cancelled','refunded') and not b.reason.strip(): raise HTTPException(422,'Informe o motivo')
  if new=='paid' and b.payment not in ('PIX','Dinheiro','Cartão'): raise HTTPException(422,'Informe a forma de pagamento')
  if (new=='repairing' and old in ('approval','waiting_parts')) or (new=='paid' and x.kind=='sale') or new=='refunded':
   for l in sorted(json.loads(x.items),key=lambda l:l['product_id']):
    p=get(s,Product,u,l['product_id'],True); move(s,u,p,l['quantity']*(1 if new=='refunded' else -1),new,id)
  x.status=new; x.reason=b.reason
  if new=='paid': x.payment=b.payment; x.paid_at=now()
  audit(s,u,'retail_'+new,id); s.commit(); return dump(x)

 class Checkout(BaseModel):
  sale_id:uuid.UUID
  items:list[Line]=Field(min_length=1,max_length=100)
  expected_total:int=Field(ge=0)
  discount:int=Field(default=0,ge=0)
  payment:str
  customer:str=Field(default='',max_length=160)
 @app.get('/pdv/products')
 def pdv_products(u:User=Depends(actor),s=Depends(db)):
  return [{k:getattr(p,k) for k in ('id','name','sku','price','stock')} for p in rows(s,Product,u)]
 @app.post('/pdv/checkout')
 def pdv_checkout(b:Checkout,u:User=Depends(actor),s=Depends(db)):
  from sqlalchemy.exc import IntegrityError
  identifier=str(b.sale_id)
  def receipt(x):
   if x.tenant_id!=u.tenant_id or x.kind!='sale' or x.status!='paid': raise HTTPException(409,'Venda indisponível para confirmação')
   return {'id':x.id,'total':x.total,'discount':x.discount or 0,'subtotal':x.total+(x.discount or 0),'payment':x.payment,'paid_at':x.paid_at,'customer':x.customer,'items':[{k:l[k] for k in ('name','quantity','price')} for l in json.loads(x.items)]}
  existing=s.get(Order,identifier)
  if existing: return receipt(existing)
  if b.payment not in ('PIX','Dinheiro','Cartão'): raise HTTPException(422,'Selecione a forma de pagamento')
  counts={}
  for l in b.items: counts[l.product_id]=counts.get(l.product_id,0)+l.quantity
  products=[(get(s,Product,u,k,True),n) for k,n in sorted(counts.items())]
  existing=s.get(Order,identifier)
  if existing: return receipt(existing)
  subtotal=sum(p.price*n for p,n in products)
  if b.discount>subtotal: raise HTTPException(422,'Desconto superior ao subtotal')
  total=subtotal-b.discount
  if total!=b.expected_total: raise HTTPException(409,'Preço alterado. Confira os produtos antes de iniciar outra venda.')
  lines=[dict(product_id=p.id,name=p.name,quantity=n,price=p.price,cost=p.cost) for p,n in products]
  x=Order(id=identifier,tenant_id=u.tenant_id,kind='sale',status='paid',customer=b.customer,items=json.dumps(lines,ensure_ascii=False),labor=0,discount=b.discount,total=total,cost=sum(p.cost*n for p,n in products),payment=b.payment,created=now(),paid_at=now())
  try:
   s.add(x);s.flush()
   for p,n in products: move(s,u,p,-n,'paid',identifier)
   audit(s,u,'pdv_sale_paid',identifier);s.commit()
  except IntegrityError:
   s.rollback();existing=s.get(Order,identifier)
   if existing:return receipt(existing)
   raise
  return receipt(x)
