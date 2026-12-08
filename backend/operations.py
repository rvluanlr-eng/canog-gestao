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
 class CashSession(Base):
  __tablename__='pdv_cash_sessions'
  id=Column(String(36),primary_key=True,default=uid); tenant_id=Column(String(36),nullable=False,index=True); operator_id=Column(String(36),nullable=False,index=True); opened=Column(String(40),nullable=False); closed=Column(String(40)); initial=Column(Integer,nullable=False); counted=Column(Integer); expected=Column(Integer); active_key=Column(String(36),unique=True)
 class CashMovement(Base):
  __tablename__='pdv_cash_movements'
  id=Column(String(36),primary_key=True); tenant_id=Column(String(36),nullable=False,index=True); session_id=Column(String(36),ForeignKey('pdv_cash_sessions.id'),nullable=False,index=True); kind=Column(String(20),nullable=False); amount=Column(Integer,nullable=False); payment=Column(String(40)); reason=Column(String(250)); created=Column(String(40),nullable=False); order_id=Column(String(36),unique=True)
 class PaymentSplit(Base):
  __tablename__='pdv_payment_splits'
  order_id=Column(String(36),ForeignKey('retail_orders.id'),primary_key=True); tenant_id=Column(String(36),nullable=False,index=True); pix=Column(Integer,nullable=False); cash=Column(Integer,nullable=False); card=Column(Integer,nullable=False); received=Column(Integer,nullable=False)
 class PaymentIn(BaseModel):
  pix:int=Field(default=0,ge=0,le=100000000)
  cash:int=Field(default=0,ge=0,le=100000000)
  card:int=Field(default=0,ge=0,le=100000000)
  received:int=Field(default=0,ge=0,le=100000000)
 class CashOpen(BaseModel):
  initial:int=Field(ge=0,le=100000000)
 class CashMove(BaseModel):
  id:uuid.UUID
  kind:str
  amount:int=Field(gt=0,le=100000000)
  reason:str=Field(min_length=1,max_length=250)
 class CashClose(BaseModel):
  session_id:str
  counted:int=Field(ge=0,le=100000000)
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
 def tables(): Base.metadata.create_all(engine,tables=[Product.__table__,Entry.__table__,Order.__table__,CashSession.__table__,CashMovement.__table__,PaymentSplit.__table__])
 def cash_lock(s,u):
  # Serialize all cash actions for this operator on PostgreSQL.
  s.scalar(select(User).where(User.id==u.id).with_for_update())
 def active_cash(s,u):
  return s.scalar(select(CashSession).where(CashSession.tenant_id==u.tenant_id,CashSession.active_key==u.id).with_for_update())
 def cash_summary(s,c):
  ms=s.scalars(select(CashMovement).where(CashMovement.session_id==c.id,CashMovement.tenant_id==c.tenant_id).order_by(CashMovement.created)).all()
  totals={k:sum(m.amount for m in ms if m.kind=='sale' and m.payment==k) for k in ('PIX','Dinheiro','Cartão')}
  for m in ms:
   if m.kind=='sale' and m.payment=='Misto':
    split=s.get(PaymentSplit,m.order_id)
    if not split or split.tenant_id!=c.tenant_id: raise HTTPException(409,'Pagamento misto sem detalhamento')
    for k,v in [('PIX',split.pix),('Dinheiro',split.cash),('Cartão',split.card)]: totals[k]+=v
  for m in ms:
   if m.kind=='refund' and m.payment in totals: totals[m.payment]-=m.amount
  expected=c.initial+totals['Dinheiro']+sum(m.amount if m.kind=='supply' else -m.amount if m.kind=='withdrawal' and m.payment=='Dinheiro' else 0 for m in ms)
  return {**dump(c),'expected':c.expected if c.closed else expected,'totals':totals,'movements':[dump(m) for m in ms]}
 @app.get('/pdv/cash')
 def cash_status(u:User=Depends(actor),s=Depends(db)):
  cash_lock(s,u); c=active_cash(s,u)
  history=s.scalars(select(CashSession).where(CashSession.tenant_id==u.tenant_id,CashSession.operator_id==u.id,CashSession.closed.is_not(None)).order_by(CashSession.closed.desc()).limit(30)).all()
  return {'active':cash_summary(s,c) if c else None,'history':[dump(h) for h in history]}
 @app.post('/pdv/cash/open')
 def cash_open(b:CashOpen,u:User=Depends(actor),s=Depends(db)):
  cash_lock(s,u)
  if active_cash(s,u): raise HTTPException(409,'Já existe um caixa aberto')
  c=CashSession(tenant_id=u.tenant_id,operator_id=u.id,active_key=u.id,opened=now(),initial=b.initial);s.add(c);s.flush();audit(s,u,'pdv_cash_open',c.id);s.commit();return cash_summary(s,c)
 @app.post('/pdv/cash/movement')
 def cash_move(b:CashMove,u:User=Depends(actor),s=Depends(db)):
  cash_lock(s,u);c=active_cash(s,u)
  if not c: raise HTTPException(409,'Abra o caixa primeiro')
  old=s.get(CashMovement,str(b.id))
  if old:
   if old.session_id!=c.id or old.kind!=b.kind or old.amount!=b.amount or old.reason!=b.reason.strip(): raise HTTPException(409,'Movimentação já utilizada')
   return cash_summary(s,c)
  if b.kind not in ('supply','withdrawal') or not b.reason.strip(): raise HTTPException(422,'Informe tipo e motivo válidos')
  if b.kind=='withdrawal' and b.amount>cash_summary(s,c)['expected']: raise HTTPException(422,'Saldo em dinheiro insuficiente')
  s.add(CashMovement(id=str(b.id),tenant_id=u.tenant_id,session_id=c.id,kind=b.kind,amount=b.amount,payment='Dinheiro',reason=b.reason.strip(),created=now()));audit(s,u,'pdv_cash_'+b.kind,c.id);s.commit();return cash_summary(s,c)
 @app.post('/pdv/cash/close')
 def cash_close(b:CashClose,u:User=Depends(actor),s=Depends(db)):
  cash_lock(s,u);c=active_cash(s,u)
  if not c or c.id!=b.session_id: raise HTTPException(409,'Caixa não está aberto')
  c.expected=cash_summary(s,c)['expected'];c.counted=b.counted;c.closed=now();c.active_key=None;audit(s,u,'pdv_cash_close',c.id);s.commit();return cash_summary(s,c)
 @app.get('/pdv/cash/history/{id}')
 def cash_history(id:str,u:User=Depends(actor),s=Depends(db)):
  c=get(s,CashSession,u,id)
  if c.operator_id!=u.id and u.role!='admin': raise HTTPException(403,'Caixa de outro operador')
  return cash_summary(s,c)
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
  if kind=='sale': raise HTTPException(409,'Registre vendas exclusivamente pelo PDV.')
  if kind not in ('sale','repair') or (kind=='sale' and (not b.items or b.labor)) or (kind=='repair' and not (b.customer.strip() and b.device.strip())): raise HTTPException(422,'Dados da operação incompletos')
  x=Order(tenant_id=u.tenant_id,kind=kind,status='draft' if kind=='sale' else 'received',created=now()); quote(s,u,b,x); s.add(x); s.flush(); audit(s,u,'retail_order',x.id); s.commit(); return dump(x)
 @app.put('/operations/orders/{id}')
 def edit_order(id:str,b:OrderIn,u:User=Depends(actor),s=Depends(db)):
  x=get(s,Order,u,id,True)
  if x.status not in ('draft','received','diagnosis','approval','waiting_parts'): raise HTTPException(409,'Orçamento bloqueado nesta etapa')
  if x.kind=='sale': raise HTTPException(409,'Vendas não podem ser editadas na gestão. Cancele o rascunho e utilize o PDV.')
  quote(s,u,b,x); audit(s,u,'retail_order_edit',id); s.commit(); return dump(x)
 @app.post('/operations/orders/{id}/action')
 def action(id:str,b:Action,u:User=Depends(actor),s=Depends(db)):
  x=get(s,Order,u,id,True); old=x.status; new=b.status
  transitions={'draft':['paid','cancelled'],'received':['diagnosis','cancelled'],'diagnosis':['approval','cancelled'],'approval':['waiting_parts','repairing','cancelled'],'waiting_parts':['repairing','cancelled'],'repairing':['testing'],'testing':['ready','repairing'],'ready':['paid'],'paid':['refunded'] if x.kind=='sale' else []}
  if x.kind=='sale' and new=='paid': raise HTTPException(409,'Finalize vendas exclusivamente pelo PDV.')
  if new not in transitions.get(old,[]): raise HTTPException(409,'Transição não permitida')
  if new in ('cancelled','refunded') and not b.reason.strip(): raise HTTPException(422,'Informe o motivo')
  if new=='refunded':
   original=s.scalar(select(CashMovement).where(CashMovement.tenant_id==u.tenant_id,CashMovement.order_id==id,CashMovement.kind=='sale'))
   if original:
    c=get(s,CashSession,u,original.session_id,True)
    split=s.get(PaymentSplit,id)
    if split and split.tenant_id!=u.tenant_id: raise HTTPException(409,'Pagamento indisponível')
    if split: amounts={'PIX':split.pix,'Dinheiro':split.cash,'Cartão':split.card}
    elif x.payment in ('PIX','Dinheiro','Cartão'): amounts={x.payment:x.total}
    else: raise HTTPException(409,'Pagamento original sem detalhamento')
    if sum(amounts.values())!=x.total: raise HTTPException(409,'Valores originais inconsistentes')
    if not c.closed and amounts.get('Dinheiro',0)>cash_summary(s,c)['expected']: raise HTTPException(409,'Saldo insuficiente no caixa original para estorno em dinheiro')
    for method,amount in amounts.items():
     if amount: s.add(CashMovement(id=uid(),tenant_id=u.tenant_id,session_id=c.id,kind='refund_closed' if c.closed else 'refund',amount=amount,payment=method,reason=('Estorno '+id+' · '+b.reason.strip())[:250],created=now()))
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
  payments:PaymentIn|None=None
  customer:str=Field(default='',max_length=160)
 @app.get('/pdv/products')
 def pdv_products(u:User=Depends(actor),s=Depends(db)):
  return [{k:getattr(p,k) for k in ('id','name','sku','price','stock')} for p in rows(s,Product,u)]
 def receipt(s,u,x):
  if x.tenant_id!=u.tenant_id or x.kind!='sale' or x.status!='paid': raise HTTPException(409,'Venda indisponível para confirmação')
  movement=s.scalar(select(CashMovement).where(CashMovement.order_id==x.id,CashMovement.tenant_id==u.tenant_id))
  if not movement: raise HTTPException(409,'Venda de outro operador')
  session=get(s,CashSession,u,movement.session_id)
  if session.operator_id!=u.id and u.role!='admin': raise HTTPException(403,'Venda de outro operador')
  operator=s.get(User,session.operator_id)
  split=s.get(PaymentSplit,x.id)
  if split and split.tenant_id!=u.tenant_id: raise HTTPException(409,'Pagamento indisponível')
  return {'operator':operator.email if operator else session.operator_id,'payments':{k:getattr(split,k) for k in ('pix','cash','card','received')} if split else None,'change':split.received-split.cash if split else 0,'id':x.id,'total':x.total,'discount':x.discount or 0,'subtotal':x.total+(x.discount or 0),'payment':x.payment,'paid_at':x.paid_at,'customer':x.customer,'items':[{k:l[k] for k in ('name','quantity','price')} for l in json.loads(x.items)]}
 @app.get('/pdv/receipts')
 def receipts(u:User=Depends(actor),s=Depends(db)):
  q=select(Order).join(CashMovement,CashMovement.order_id==Order.id).join(CashSession,CashSession.id==CashMovement.session_id).where(Order.tenant_id==u.tenant_id,CashMovement.tenant_id==u.tenant_id,CashSession.tenant_id==u.tenant_id,Order.kind=='sale',Order.status=='paid')
  if u.role!='admin': q=q.where(CashSession.operator_id==u.id)
  return [{'id':x.id,'paid_at':x.paid_at,'total':x.total,'customer':x.customer} for x in s.scalars(q.order_by(Order.paid_at.desc()).limit(100)).all()]
 @app.get('/pdv/receipts/{id}')
 def get_receipt(id:str,u:User=Depends(actor),s=Depends(db)):
  return receipt(s,u,get(s,Order,u,id))
 @app.post('/pdv/checkout')
 def pdv_checkout(b:Checkout,u:User=Depends(actor),s=Depends(db)):
  from sqlalchemy.exc import IntegrityError
  identifier=str(b.sale_id)
  cash_lock(s,u)
  existing=s.get(Order,identifier)
  if existing: return receipt(s,u,existing)
  c=active_cash(s,u)
  if not c: raise HTTPException(409,'Abra o caixa antes de vender')
  if b.payment not in ('PIX','Dinheiro','Cartão','Misto'): raise HTTPException(422,'Selecione a forma de pagamento')
  counts={}
  for l in b.items: counts[l.product_id]=counts.get(l.product_id,0)+l.quantity
  products=[(get(s,Product,u,k,True),n) for k,n in sorted(counts.items())]
  existing=s.get(Order,identifier)
  if existing: return receipt(s,u,existing)
  subtotal=sum(p.price*n for p,n in products)
  if b.discount>subtotal: raise HTTPException(422,'Desconto superior ao subtotal')
  total=subtotal-b.discount
  if total!=b.expected_total: raise HTTPException(409,'Preço alterado. Confira os produtos antes de iniciar outra venda.')
  pay=b.payments
  if pay is None:
   if b.payment=='Misto': raise HTTPException(422,'Informe os pagamentos')
   pay=PaymentIn(pix=total if b.payment=='PIX' else 0,cash=total if b.payment=='Dinheiro' else 0,card=total if b.payment=='Cartão' else 0,received=total if b.payment=='Dinheiro' else 0)
  if pay.pix+pay.cash+pay.card!=total or pay.received<pay.cash or (not pay.cash and pay.received): raise HTTPException(422,'Confira os valores recebidos e o troco')
  methods=[k for k,v in [('PIX',pay.pix),('Dinheiro',pay.cash),('Cartão',pay.card)] if v]
  method='Misto' if len(methods)>1 else methods[0] if methods else 'PIX'
  if method!=b.payment and total: raise HTTPException(422,'Forma de pagamento incompatível')
  lines=[dict(product_id=p.id,name=p.name,quantity=n,price=p.price,cost=p.cost) for p,n in products]
  x=Order(id=identifier,tenant_id=u.tenant_id,kind='sale',status='paid',customer=b.customer,items=json.dumps(lines,ensure_ascii=False),labor=0,discount=b.discount,total=total,cost=sum(p.cost*n for p,n in products),payment=method,created=now(),paid_at=now())
  try:
   s.add(x);s.flush()
   for p,n in products: move(s,u,p,-n,'paid',identifier)
   s.add(PaymentSplit(order_id=identifier,tenant_id=u.tenant_id,**pay.model_dump()))
   s.add(CashMovement(id=uid(),tenant_id=u.tenant_id,session_id=c.id,kind='sale',amount=total,payment=method,created=now(),order_id=identifier))
   audit(s,u,'pdv_sale_paid',identifier);s.commit()
  except IntegrityError:
   s.rollback();existing=s.get(Order,identifier)
   if existing:return receipt(s,u,existing)
   raise
  return receipt(s,u,x)
