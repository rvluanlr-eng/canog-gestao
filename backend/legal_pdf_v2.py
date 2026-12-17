import io,re
from pathlib import Path
from xml.sax.saxutils import escape
from calendar import monthrange
from datetime import date
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from legal_pdf import brl,date_br

def words(n):
 if n<0: raise ValueError('Valor negativo')
 small='zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove'.split()
 tens='zero dez vinte trinta quarenta cinquenta sessenta setenta oitenta noventa'.split()
 hundreds='zero cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos'.split()
 if n<20:return small[n]
 if n<100:return tens[n//10]+(' e '+words(n%10) if n%10 else '')
 if n==100:return 'cem'
 if n<1000:return hundreds[n//100]+(' e '+words(n%100) if n%100 else '')
 for base,singular,plural in [(1000000000,'bilhão','bilhões'),(1000000,'milhão','milhões'),(1000,'mil','mil')]:
  if n>=base:
   q,r=divmod(n,base); a='mil' if base==1000 and q==1 else words(q)+' '+(singular if q==1 else plural)
   return a+((' e ' if r<100 or r%100==0 else ' ')+words(r) if r else '')
def amount(c):
 r,k=divmod(c,100); a=words(r)+(' real' if r==1 else ' reais') if r or not k else ''
 if k:a+=(' e ' if a else '')+words(k)+(' centavo' if k==1 else ' centavos')
 return 'R$ '+brl(c)+' ('+a.upper()+')'
def quantity(n,unit):return f'{n} ({words(n).upper()}) {unit}'
def duration(start,end):
 if end<=start:raise ValueError('Data de término deve ser posterior à data do contrato/entrega.')
 m=(end.year-start.year)*12+end.month-start.month
 def shift(m):
  y,mo=divmod(start.year*12+start.month-1+m,12);mo+=1
  return date(y,mo,min(start.day,monthrange(y,mo)[1]))
 if shift(m)>end:m-=1
 d=(end-shift(m)).days
 return ' E '.join(([quantity(m,'MÊS' if m==1 else 'MESES')] if m else [])+([quantity(d,'DIA' if d==1 else 'DIAS')] if d else []))
# The approved contract highlights specific fields and phrases, not entire paragraphs.
# Escape both the template text and the user-supplied values before introducing PDF markup.
TOKEN=re.compile(r'\{\{(\w+)\}\}')
BOLD_FIELDS={
 'customer_name','customer_marital_status','customer_occupation','customer_cpf',
 'customer_address','customer_postal_code','customer_phone','customer_email','customer_instagram',
 'guarantor_name','guarantor_marital_status','guarantor_cpf','guarantor_address',
 'guarantor_postal_code','guarantor_phone','guarantor_instagram',
 'model','capacity','color','imei','serial','device_condition',
 'duration','end_date','count','installment','first_due','activation',
}
CONTRACT_TITLE='CONTRATO DE LOCAÇÃO DE BEM MÓVEL COM OPÇÃO FACULTATIVA DE AQUISIÇÃO AO FINAL DO PRAZO'

def bold(value):
 return '<b>'+escape(str(value))+'</b>'

def highlight_paragraph(line,values,entry_markup):
 # Context-dependent static highlights from the original approved PDF.
 marked=escape(line)
 phrases=[]
 if line.startswith('CANOG IPHONES BM,'):
  phrases=['CANOG IPHONES BM','CAIO HENRIQUE NOGUEIRA','LOCADORA']
 elif line.startswith('{{customer_name}}'):
  phrases=['BRASILEIRO(A)','LOCATÁRIO']
 elif line.startswith('{{guarantor_name}}'):
  phrases=['BRASILEIRO(A)','FIADOR']
 elif line.startswith('As partes acima qualificadas'):
  phrases=[CONTRACT_TITLE]
 elif line.startswith('• O estado de funcionamento e de conservação'):
  phrases=['Termo de Vistoria e Entrega (Anexo I)']
 elif line.startswith('Parágrafo único.'):
  phrases=['Parágrafo único.']
 elif line.startswith('• Pela locação do bem descrito'):
  phrases=['MENSAIS']
 elif line.startswith('• Para a efetivação da locação'):
  phrases=['Taxa de Ativação']
 elif line.startswith('• Obrigações da LOCADORA:') or line.startswith('• Obrigações do LOCATÁRIO:'):
  return bold(line)
 elif re.match(r'^§[1-5]º\.',line):
  phrases=[line.split(' ',1)[0]]
 for phrase in phrases:
  marked=marked.replace(escape(phrase),bold(phrase),1)
 def field(m):
  key=m[1]
  if key=='entry_description':return entry_markup
  value=values[key]
  return bold(value) if key in BOLD_FIELDS else escape(str(value))
 return TOKEN.sub(field,marked)

def generate_v2(c,customer,guarantor,device,details):
 v={}
 for prefix,obj in [('customer',customer),('guarantor',guarantor)]:
  for k in ('name','cpf','address','phone','email'):v[prefix+'_'+k]=getattr(obj,k,None)
 for k in ('customer_marital_status','customer_occupation','customer_postal_code','guarantor_postal_code','customer_instagram','guarantor_instagram','guarantor_marital_status','device_condition','entry_payment_method'):v[k]=getattr(details,k,None)
 for k in ('model','capacity','color','imei'):v[k]=getattr(device,k,None)
 v['serial']=device.serial_number
 for prefix in ('customer','guarantor'):
  addr=str(v[prefix+'_address'] or '')
  postal=str(v[prefix+'_postal_code'] or '')
  # Remove only an explicit CEP matching the separately stored CEP.
  v[prefix+'_address']=re.sub(r'[,; ]*\bCEP\s*:?\s*(\d{5}-?\d{3})',lambda m: '' if re.sub(r'\D','',m[1])==re.sub(r'\D','',postal) else m[0],addr,flags=re.I).strip(' ,;')
 optional={'customer_instagram','guarantor_instagram','guarantor_marital_status','device_condition','entry_payment_method'}
 for k in optional:v[k]=str(v[k] or '').strip()
 if v['device_condition'] and v['device_condition'].lower() not in ('novo','seminovo'):raise ValueError('Informe condição do aparelho: Novo ou Seminovo.')
 if not c.entry_cents:v['entry_payment_method']='Sem entrada em dinheiro'
 required=[k for k,x in v.items() if k not in optional|{'guarantor_email'} and not str(x or '').strip()]
 if required:raise ValueError('Preencha os dados complementares: '+', '.join(required))
 start=c.delivered_at.date() if c.delivered_at else details.contract_date
 if c.first_due:
  due=c.first_due
  y,m=divmod(due.year*12+due.month-1+c.installments_count-1,12)
  last=date(y,m+1,min(due.day,monthrange(y,m+1)[1]))
  if details.contract_end_date<last:
   raise ValueError('Data de término anterior à última parcela ('+date_br(last)+'). Corrija a data de término nos dados complementares.')
 entry=bold(amount(c.entry_cents+c.trade_in_cents))+' de entrada ('+bold(amount(c.entry_cents))+(' em '+bold(v['entry_payment_method']) if v['entry_payment_method'] else '') if c.entry_cents else bold(amount(c.trade_in_cents))+' de entrada ('
 if c.trade_in_cents:entry+=(' e ' if c.entry_cents else '')+bold(amount(c.trade_in_cents))+' em aparelho dado na troca'
 if not c.entry_cents and not c.trade_in_cents:entry+='sem entrada'
 entry+=') no ato da assinatura do contrato'
 v.update(duration=duration(start,details.contract_end_date),end_date=date_br(details.contract_end_date),first_due=date_br(c.first_due),count=f'{c.installments_count} ({words(c.installments_count).upper()})',installment=amount(c.installment_cents),activation=amount(details.activation_fee_cents),residual=amount(c.residual_cents))
 raw=Path(__file__).with_name('contract_v2.txt').read_text(encoding='utf8')
 for k in ('customer_instagram','guarantor_instagram'):
  if not v[k]:raw=raw.replace(', Instagram: {{'+k+'}}','')
 if not v['guarantor_marital_status']:raw=raw.replace(', {{guarantor_marital_status}}','')
 if not v['device_condition']:raw=raw.replace('Condição: {{device_condition}}\n\n','')
 if not v['customer_instagram']:
  raw=raw.replace('• O perfil de Instagram informado é de sua titularidade;\n\n','').replace('• Autoriza sua utilização como meio complementar de identificação, comunicação contratual, prevenção à fraude e eventual localização para fins contratuais.\n\n','')
 if not v['guarantor_instagram']:raw=raw.replace('seus dados e perfil de Instagram','seus dados')
 out=io.BytesIO(); doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=54,rightMargin=54,topMargin=50,bottomMargin=50)
 body=ParagraphStyle('body',fontName='Times-Roman',fontSize=11,leading=15,spaceAfter=9,alignment=4)
 heading=ParagraphStyle('heading',parent=body,fontName='Times-Bold',keepWithNext=True,alignment=0,spaceBefore=10)
 cell=ParagraphStyle('cell',parent=body,spaceAfter=0,alignment=0)
 small=ParagraphStyle('small',parent=body,fontName='Helvetica',fontSize=8,leading=10,spaceAfter=3,alignment=0)
 section=ParagraphStyle('section',parent=small,fontName='Helvetica',textColor=colors.white,backColor=colors.HexColor('#222222'),borderPadding=4,spaceBefore=8,spaceAfter=5,keepWithNext=True)
 story=[]
 device_rows=[]
 device_group_start=None
 def flush_device_table():
  nonlocal device_rows,device_group_start
  if not device_rows:return
  t=Table(device_rows,colWidths=[145,330],splitByRow=0,splitInRow=0)
  t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.5,colors.grey),('VALIGN',(0,0),(-1,-1),'TOP')]))
  # Move the entire table, its clause title and introductory paragraph together.
  # No row splitting, even if a previous page has room for just the first row.
  start_index=device_group_start if device_group_start is not None else len(story)
  prefix=story[start_index:]
  del story[start_index:]
  story.append(KeepTogether(prefix+[t,Spacer(1,10)]))
  device_rows=[];device_group_start=None
 for line in raw.split('\n\n'):
  line=line.strip()
  if line.startswith(('Modelo:','Capacidade:','Cor:','IMEI:','Nº de série:','Condição:')):
   label,value=line.split(':',1)
   device_rows.append([Paragraph(escape(label+':'),cell),Paragraph(highlight_paragraph(value.strip(),v,entry),cell)])
   continue
  flush_device_table()
  if line.startswith('CLÁUSULA PRIMEIRA – DO OBJETO DO CONTRATO'):
   device_group_start=len(story)
  if line:story.append(Paragraph(highlight_paragraph(line,v,entry),heading if line.startswith(('CLÁUSULA','CONTRATO DE LOCAÇÃO')) else body))
 flush_device_table()
 def section_title(title,instruction=''):
  return Paragraph(bold(title)+(' '+escape(instruction) if instruction else ''),section)
 annex_fields=[('Nome',customer.name),('CPF',customer.cpf),('Modelo',device.model),('Capacidade',device.capacity),('Cor',device.color),('IMEI',device.imei)]
 if v['device_condition']:annex_fields.append(('Condição',v['device_condition']))
 annex_identity=' | '.join(escape(label)+': '+(escape(str(value)) if label=='Condição' else bold(value)) for label,value in annex_fields)
 story.extend([PageBreak(),Paragraph('CANOG — ANEXO I — Termo de Vistoria e Entrega do Aparelho',heading),Paragraph('Contrato assinado em: '+bold(date_br(details.contract_date))+' | Data da vistoria: '+bold(date_br(details.inspection_date)),small),Paragraph('Antes de você levar o aparelho, vamos conferir tudo juntos. Marque cada item e, se notar qualquer coisa, escreva em <b>Observações</b>. Isso protege você e a loja.',small),section_title('1 Seus dados e o aparelho'),Paragraph(annex_identity,small),section_title('2 Está tudo funcionando?','marque Sim ou Não em cada item')])
 rows=[['O que conferimos','Como testamos com você','Sim','Não']]+[[a,b,'[ ]','[ ]'] for a,b in [('Liga e funciona normalmente','Ligamos o aparelho e navegamos pelos menus'),('Tela sem manchas, linhas ou pontos','Olhamos a tela com fundo branco e com fundo escuro'),('Toque funciona na tela inteira','Arrastamos um ícone por todos os cantos'),('Face ID','Cadastramos seu rosto e desbloqueamos'),('Câmeras traseira e frontal','Tiramos uma foto com cada uma'),('Som e microfone','Tocamos um som e gravamos um áudio'),('Ligação e chip','Fizemos uma ligação de teste'),('Botões','Liga/desliga, volume e silencioso'),('Carregamento','Conectamos no carregador e ele carregou'),('Wi-Fi e internet','Conectamos e abrimos uma página')]]
 def table(rows,widths):
  t=Table([[Paragraph(bold(x) if i==0 or j==0 else escape(x),small) for j,x in enumerate(r)] for i,r in enumerate(rows)],colWidths=widths);t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('VALIGN',(0,0),(-1,-1),'TOP')]));return t
 story.extend([table(rows,[165,240,35,35]),section_title('3 Bateria'),Paragraph('<b>Saúde da bateria:</b> ________ % (vista juntos em Ajustes › Bateria › Saúde da Bateria)',small),section_title('4 Como está por fora?','marque uma opção por linha'),table([['Parte do aparelho','Sem marcas','Riscos leves','Trincado ou amassado']]+[[x,'[ ]','[ ]','[ ]'] for x in ['Tela (frente)','Traseira','Laterais','Lentes das câmeras']],[150,100,100,125]),section_title('5 O que você está levando junto'),Paragraph('[ ] Capa   [ ] Película aplicada   [ ] Carregador   [ ] Caixa',small),section_title('6 Observações'),Paragraph('Algum risco, marca ou detalhe que você quer deixar anotado? Escreva aqui.',small),Paragraph('________________________________________________________________________________',small),section_title('7 Confirmação'),Paragraph('[ ] Tiramos fotos do aparelho na sua frente   [ ] Gravamos o vídeo do teste',small),Paragraph('Eu conferi o aparelho junto com a Canog, testei os itens acima e confirmo que as informações deste termo estão corretas. As fotos e o vídeo feitos hoje fazem parte deste documento.',small),Spacer(1,15),Paragraph('__________________________                       __________________________',small),Paragraph('Assinatura do cliente                                      Canog — quem fez a conferência',small),Paragraph('Este termo é o Anexo I do contrato de locação do aparelho identificado acima e faz parte dele. Feito em 2 vias: uma fica com você, outra com a loja.',small),PageBreak(),Paragraph('CLÁUSULA DÉCIMA NONA – DAS DISPOSIÇÕES GERAIS',heading)])
 for x in ['O presente contrato representa o acordo integral entre as partes, substituindo quaisquer outros acordos, propostas ou comunicações, orais ou escritas, anteriores a esta data.','Se qualquer disposição deste contrato for considerada nula, ilegal, ou inexequível, as demais disposições permanecerão em pleno vigor e efeito.','Este contrato obriga as partes, seus herdeiros e sucessores a qualquer título.']:story.append(Paragraph('• '+x,body))
 story.append(Paragraph('Barra Mansa-RJ, '+bold(date_br(details.contract_date)),body))
 for x in [bold('LOCADORA')+' — CANOG IPHONES BM — Representante legal: CAIO HENRIQUE NOGUEIRA — CPF: 133.752.547-25',bold('LOCATÁRIO')+' — '+bold(customer.name)+' — CPF: '+bold(customer.cpf),bold('FIADOR')+' — '+bold(guarantor.name)+' — CPF: '+bold(guarantor.cpf),bold('Testemunha')+' — Nome: ____________________ CPF: ____________________']:
  story.extend([Spacer(1,35),Paragraph('________________________________________',body),Paragraph(x,body)])
 class NumberedCanvas(pdfcanvas.Canvas):
  def __init__(self,*args,**kwargs):
   super().__init__(*args,**kwargs);self.states=[]
  def showPage(self):
   self.states.append(dict(self.__dict__));self._startPage()
  def save(self):
   total=len(self.states)
   for state in self.states:
    self.__dict__.update(state);self.setFont('Times-Roman',9);self.drawCentredString(A4[0]/2,25,f'Página {self._pageNumber} de {total}');super().showPage()
   super().save()
 doc.build(story,canvasmaker=NumberedCanvas);return out.getvalue()
