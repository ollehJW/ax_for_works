"""Render eight original service thumbnails. Requires Pillow; no external data."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math, json
OUT=Path(__file__).resolve().parents[1]
W,H,S=800,450,2
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
BOLD='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
SERVICES=[
 ('WiaMeet','회의 녹음을\n회의록으로','녹음 분석 · 화자 확인 · 회의록 작성','#315DE5',['회의 녹음','화자 확인','회의록 완성'],'meet'),
 ('WiaReport','한 주의 업무를\n주간보고로','진행 실적 · 이슈 · 차주 계획','#25447C',['업무 기록','과제별 정리','주간보고 완성'],'report'),
 ('WiaNews','관심 기술을\n뉴스레터로','기사 수집 · 핵심 요약 · 이메일 구독','#007D76',['관심 주제','기사 요약','뉴스레터 구독'],'news'),
 ('WiaCoding','업무 아이디어를\n개발 프롬프트로','과제 정의 · 요구사항 정리 · 프롬프트 작성','#7445C5',['아이디어','맞춤 질문','프롬프트 완성'],'coding'),
 ('WiaVoice','입력한 문장을\nAI 목소리로','텍스트 입력 · 목소리 선택 · 음성 생성','#C35F30',['텍스트 입력','목소리 선택','음성 생성'],'voice'),
 ('WiaAssist','메일과 대화를\n업무 브리핑으로','메일 · Teams · 할 일 확인','#256E9D',['메일 · Teams','업무 정리','브리핑 확인'],'assist'),
 ('WiaResearch','논문과 특허로\n기술 동향 탐색','논문 탐색 · 연구 요약 · 특허 동향','#286F68',['기술 탐색','논문 · 특허','연구 동향'],'research'),
 ('Confluence Studio','업무 자료를\nConfluence 문서로','자료 첨부 · 초안 편집 · 페이지 발행','#2B65BA',['자료 첨부','초안 편집','페이지 발행'],'studio'),
]
def rgb(c): return tuple(int(c[i:i+2],16) for i in (1,3,5))
def tint(c,k=.91): return tuple(round(v*(1-k)+255*k) for v in rgb(c))
fonts={}
def font(sz,b=False):
 key=(sz,b)
 if key not in fonts:fonts[key]=ImageFont.truetype(BOLD if b else FONT,int(sz*S),index=0)
 return fonts[key]
def render(item,t):
 name,title,sub,c,steps,kind=item
 im=Image.new('RGB',(W*S,H*S),'#F5F7FB');d=ImageDraw.Draw(im)
 def box(x,y,w,h,fill='#FFFFFF',radius=12,outline=None):d.rounded_rectangle((int(x*S),int(y*S),int((x+w)*S),int((y+h)*S)),radius=int(radius*S),fill=fill,outline=outline,width=S)
 def line(x,y,x2,y2,fill='#DCE3ED',width=2):d.line((int(x*S),int(y*S),int(x2*S),int(y2*S)),fill=fill,width=max(1,int(width*S)))
 def txt(x,y,s,size=16,fill='#172A43',bold=False):d.text((int(x*S),int(y*S)),s,font=font(size,bold),fill=fill,spacing=6*S)
 def check(x,y):line(x,y+5,x+5,y+10,c,2);line(x+5,y+10,x+13,y,c,2)
 def arrow(x,y):line(x,y,x+23,y,c,2);line(x+17,y-5,x+23,y,c,2);line(x+17,y+5,x+23,y,c,2)
 def row(y,label,n=0,checked=True):
  box(379,y,348,39,tint(c,.96),8)
  if checked:check(392,y+13)
  else:txt(391,y+8,f'{n:02}',13,c,True)
  txt(417,y+7,label,16)
 def bars(x,y,width=190,count=3,progress=1):
  for j in range(count):
   ww=width*(1-.15*(j%3));box(x,y+j*17,ww,5,'#E4EAF1',2)
   if progress>j/count:box(x,y+j*17,ww*min(1,(progress-j/count)*count),5,tint(c,.6),2)
 phase=min(2,int(t/2.5));p=(t%2.5)/2.5
 # Large quiet identity region and contrasting UI preview.
 box(338,-40,520,520,tint(c,.93),70)
 txt(32,21,'AX / FOR WORKS',12,'#64758A',True)
 txt(32,70,name,25 if len(name)<18 else 21,c,True)
 txt(30,125,title,31,'#132640',True)
 for i,s in enumerate(sub.split(' · ')):txt(32,239+i*26,s,17,'#63738A')
 box(355,66,414,293,'#DCE4EE',19)
 box(350,60,414,293,'#FFFFFF',19)
 box(350,60,414,37,tint(c,.97),19)
 box(350,82,414,15,tint(c,.97),0)
 for i in range(3):box(367+i*12,75,5,5,['#C2CAD5','#C2CAD5',c][i],3)
 txt(415,66,'사용 흐름 예시',12,'#748197')
 txt(371,109,steps[phase],20,c,True)
 # Each service has a distinct input/output illustration.
 if kind=='meet':
  box(375,151,352,48,tint(c,.94),10);txt(390,161,'회의 녹음',16,c,True)
  for j in range(27):
   hh=6+22*abs(math.sin(j*1.4+t*3));line(509+j*7,175-hh/2,509+j*7,175+hh/2,c,3)
  if phase==0:
   txt(390,216,'“시범 적용 범위를 정하겠습니다.”',16);bars(391,252,295,3,.6+.4*p)
  elif phase==1:
   row(212,'화자 1   적용 범위 논의');row(259,'화자 2   검토안 준비')
  else:
   row(212,'논의 사항 · 시범 적용 범위');row(259,'후속 업무 · 검토안 준비')
 elif kind=='report':
  for j,(label,detail) in enumerate([('진행 실적','업무 분석 완료'),('리스크 / 이슈','연계 데이터 확인'),('차주 계획','시범 적용 준비')]):
   yy=154+j*52;box(377,yy,350,44,tint(c,.96),8);txt(390,yy+11,label,14,c,True)
   if j<=phase:txt(514,yy+10,detail,15);check(704,yy+16)
 elif kind=='news':
  box(376,151,352,38,tint(c,.94),9);txt(391,158,'관심 주제 : 제조 AI',16,c,True)
  row(201,'제조 AI 기술 동향',1,phase>0);row(248,'비전 검사 적용 사례',2,phase>0)
  if phase==2:box(485,301,243,32,c,8);txt(502,306,'주간 뉴스레터 구독',14,'white',True)
 elif kind=='coding':
  if phase<2:
   box(378,155,312,54,tint(c,.92),12);txt(393,165,'반복 업무를 줄이고 싶어요.',16)
   if phase>=1:
    box(411,226,318,64,'#F3F5F9',12);txt(425,235,'누가 사용하나요?\n어떤 기능이 필요한가요?',15)
   else:bars(395,239,280,3,p)
  else:
   box(378,151,350,167,'#F7F5FC',11);txt(394,160,'개발 프롬프트.md',17,c,True)
   txt(394,201,'# 목표\n팀 업무 요청 관리 도구\n# 기능\n요청 등록 · 진행 상태 조회',15)
 elif kind=='voice':
  box(377,152,350,69,tint(c,.94),10)
  text='안녕하세요. 위아 보이스입니다.'
  txt(391,173,text[:max(1,int(len(text)*min(1,p*2+.2)))] if phase==0 else text,17)
  if phase==1:
   for j,label in enumerate(['차분하게','친근하게','또렷하게']):
    box(379+j*117,244,108,43,c if j==1 else tint(c,.93),10);txt(391+j*117,255,label,14,'white' if j==1 else c,True)
  else:
   for j in range(44):
    hh=5+(36 if phase==2 else 8)*abs(math.sin(j*.7+t*5));line(390+j*7.5,271-hh/2,390+j*7.5,271+hh/2,c,3)
   txt(390,308,'AI 음성 생성' if phase==2 else '텍스트를 입력하세요',13,'#78879A')
 elif kind=='assist':
  box(378,151,165,45,tint(c,.92),9);txt(393,161,'메일',18,c,True)
  box(558,151,169,45,tint(c,.92),9);txt(575,161,'Teams 대화',18,c,True)
  if phase==0:bars(391,220,299,5,.4+.6*p)
  else:
   row(212,'확인할 업무 · 자료 검토');row(259,'다가오는 일정 · 팀 회의')
   if phase==2:txt(391,310,'원문 출처와 함께 확인',13,c,True)
 elif kind=='research':
  box(377,151,350,36,tint(c,.94),8);txt(391,156,'탐색 주제 : 머신비전',16,c,True)
  for j,(a,b) in enumerate([('논문','연구 결과 · 벤치마크'),('특허','공개 기술 · 도면')]):
   xx=378+j*179;box(xx,203,170,113,'#F4F7F9',10);txt(xx+13,212,a,19,c,True);txt(xx+13,245,b,12);bars(xx+13,278,133,2,min(1,.3+phase*.3+p*.3))
  if phase==2:check(703,119)
 elif kind=='studio':
  if phase==0:
   for j,label in enumerate(['업무 자료.pdf','참고 내용.docx']):row(157+j*60,label,j+1,False)
   txt(393,294,'자료를 모아 초안 작성',15,c)
  else:
   box(378,151,350,170,'#F5F8FD',10);txt(394,164,'프로젝트 업무 가이드',18,c,True)
   txt(394,200,'개요',14,bold=True);bars(394,231,306,4,min(1,p+.4) if phase==1 else 1)
   if phase==2:box(590,283,121,29,c,7);txt(605,286,'페이지 발행',13,'white',True)
 # Three-step strip; service remains identifiable on every frame.
 line(32,376,768,376,'#DFE6EF',1)
 for j,label in enumerate(steps):
  x=34+j*254;active=j==phase
  box(x,395,24,24,c if active else '#E1E7F0',8)
  txt(x+7,397,str(j+1),12,'white' if active else '#687A90',True)
  txt(x+34,394,label,16,c if active else '#728198',active)
  if j<2:arrow(x+214,407)
 # Brief fade to the opening gives the loop a softer reset.
 if t>7.6:
  alpha=(t-7.6)/.4*.45
  im=Image.blend(im,Image.new('RGB',im.size,'#F5F7FB'),alpha)
 return im.resize((W,H),Image.Resampling.LANCZOS)

def main():
 manifest=[];covers=[]
 for item in SERVICES:
  frames=[render(item,k*.08) for k in range(100)]
  # One shared palette per GIF avoids frame-to-frame palette flicker.
  atlas=Image.new('RGB',(W*3,H))
  for j,k in enumerate([10,45,80]):atlas.paste(frames[k],(j*W,0))
  pal=atlas.quantize(colors=160,method=Image.Quantize.MEDIANCUT)
  converted=[f.quantize(palette=pal,dither=Image.Dither.NONE) for f in frames]
  path=OUT/(item[0].replace(' ','_')+'.gif')
  converted[0].save(path,save_all=True,append_images=converted[1:],duration=80,loop=0,optimize=True,disposal=1)
  with Image.open(path) as check:
   duration=0
   for i in range(check.n_frames):check.seek(i);duration+=check.info.get('duration',0)
   assert duration==8000 and check.size==(W,H)
  manifest.append({'service':item[0],'file':path.name,'width':W,'height':H,'seconds':duration/1000,'bytes':path.stat().st_size})
  covers.append(frames[80]);print(item[0],path.stat().st_size,flush=True)
 sheet=Image.new('RGB',(W*2,H*4),'white')
 for j,f in enumerate(covers):sheet.paste(f,((j%2)*W,(j//2)*H))
 sheet.save(OUT/'preview.jpg',quality=90)
 (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
