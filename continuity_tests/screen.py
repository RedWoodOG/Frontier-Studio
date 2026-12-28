import sys,threading,tempfile,os
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from playwright.sync_api import sync_playwright
import owner,continuity as core,coordinator as svc
from continuity_fixture import fixture,request
from continuity_hook import hook
with tempfile.TemporaryDirectory() as td,sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('FRONTIER_TEST_BROWSER'))
 os.environ['LOCALAPPDATA']=td
 f,roots=fixture(Path(td))
 owner.DB=f
 s=owner.StudioServer(('127.0.0.1',0),owner.Handler);owner.URL='http://127.0.0.1:'+str(s.server_port)
 threading.Thread(target=s.serve_forever,daemon=True).start()
 try:
  r=roots['amber'];(r/'harbor.svg').write_text('<svg/>')
  core.run(f,'continuity_record','amber',request(r,subject='map',text='Exported the harbor sign and checked its dimensions.',kind='Worked',attempt='Export 1',source='harbor.svg',evidence='SVG size checked',next='Compare the sign from the ferry landing at dusk.',previous=1,event='harbor-sign'))
  svc.manage(f,'start')
  hook(f,'claude',dict(cwd=str(r),session_id='demo',prompt='The map?',hook_event_name='UserPromptSubmit'))
  page=b.new_page(viewport={'width':1440,'height':1050})
  page.set_default_timeout(6000)
  page.on('pageerror',lambda e:print(str(e)[:100]))
  page.goto(owner.URL+'/?project=amber#'+owner.TOKEN)
  page.wait_for_selector('#projects option',state='attached')
  page.click('#continuity')
  page.wait_for_selector('.cc-grid')
  page.fill('#cc-query','What were we thinking about the map?')
  page.click('#cc-preview')
  page.get_by_text('Preview updated').wait_for()
  page.screenshot(path='../proof/studio.png')
  page.click('#cc-test')
  page.get_by_text('Passed.',exact=False).first.wait_for()
  page.get_by_text('Correct a creator decision').click()
  for x,y in dict(sub='map',area='port',text='Use live tide rendering.',why='Tidal channels move.').items():page.fill('#cc-'+x,y)
  page.click('#cc-save')
  page.get_by_text('Creator decision recorded.').wait_for()
  page.locator('#modal').evaluate('(e)=>e.scrollTop=0')
  page.screenshot(path='../proof/corrected.png')
  print('studio decision',core.run(f,'continuity_context','amber',request(r,message='port map'))['revision'])
 finally:
  b.close();s.shutdown();s.server_close();svc.manage(f,'stop')
