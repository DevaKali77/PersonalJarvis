import json,subprocess
import shutil
from types import SimpleNamespace
import pytest
from dodaios.plugins.tool import chrome_tabs as module


async def test_ambiguous_tab_is_not_reported_activated(monkeypatch):
    monkeypatch.setattr(module.sys,'platform','darwin')
    monkeypatch.setattr(module,'run_chrome_action',lambda _: {'status':'ambiguous_tab','matches':[{'tab_id':1},{'tab_id':2}]})
    result=await module.ChromeTabsTool().execute({'action':'activate','query':'CRM'},None)
    assert not result.success
    assert len(result.output['matches'])==2


async def test_automation_denial_is_actionable_and_never_retried(monkeypatch):
    calls=[]
    def denied(args):
        calls.append(args)
        raise subprocess.CalledProcessError(1,[],stderr='Not authorized to send Apple events. (-1743)')
    monkeypatch.setattr(module.sys,'platform','darwin');monkeypatch.setattr(module,'run_chrome_action',denied)
    result=await module.ChromeTabsTool().execute({'action':'find','query':'CRM'},None)
    assert not result.success and result.output['status']=='needs_user_permission'
    assert len(calls)==1 and 'Privacy & Security' in result.error


def test_arguments_are_data_and_no_shell_is_used(monkeypatch):
    calls=[]
    monkeypatch.setattr('dodaios.platform.session_control.macos_session_blocker',lambda:None)
    def fake(argv,**kwargs):
        calls.append((argv,kwargs));return SimpleNamespace(stdout='{"status":"matches"}')
    monkeypatch.setattr(module.subprocess,'run',fake)
    args={'action':'find','query':'"; do shell script "bad"'}
    module.run_chrome_action(args)
    assert json.loads(calls[0][0][-1])==args
    assert calls[0][1]['shell'] is False


def chrome_script(args, windows):
    """Execute the shipped JXA logic against a recording Chrome dictionary."""
    node = shutil.which('node')
    if not node:
        pytest.skip('Node is required to execute the native script logic')
    harness = '''
const source=JSON.parse(process.argv[1]), args=JSON.parse(process.argv[2]);
const mutations=[];
const windows=source.map(data=>{
 const tabs=data.titles.map((title,i)=>({id:()=>data.id*100+i,title:()=>title}));
 let active=1;
 return {id:()=>data.id,tabs:()=>tabs,activeTab:()=>tabs[active-1],
  set activeTabIndex(i){active=i;mutations.push(['tab',data.id,i]);},
  set index(i){mutations.push(['window',data.id,i]);}};
});
global.Application=()=>({running:()=>true,windows:()=>windows,
 activate:()=>mutations.push(['activate'])});
'''
    result = subprocess.run([node,'-e',harness+module._SCRIPT+
                             '\nconsole.log(JSON.stringify({result:JSON.parse(run([JSON.stringify(args)])),mutations}));',
                             json.dumps(windows),json.dumps(args)],
                            check=True,capture_output=True,text=True,timeout=5)
    return json.loads(result.stdout)


def test_duplicate_titles_never_activate_a_tab():
    result=chrome_script({'action':'activate','query':'CRM'},
                         [{'id':1,'titles':['CRM']},{'id':2,'titles':['CRM']}])
    assert result['result']['status']=='ambiguous_tab'
    assert result['mutations']==[]


def test_most_tabs_and_normalized_title_select_correct_stable_id():
    result=chrome_script({'action':'activate','query':'D Kalis Scales','window_choice':'most_tabs'},
                         [{'id':1,'titles':['CRM']},
                          {'id':2,'titles':['Other','D’Kali’s Scales – Google Sheets']}])
    assert result['result']['tab_id']==201
    assert result['result']['selection_verified'] is True
    assert result['result']['verified'] is False
    assert result['mutations']==[['tab',2,2],['window',2,1],['activate']]


def test_tied_most_tabs_refuses_to_guess_a_window():
    result=chrome_script({'action':'focus_window','window_choice':'most_tabs'},
                         [{'id':1,'titles':['One']},{'id':2,'titles':['Two']}])
    assert result['result']['status']=='ambiguous_window'
    assert result['mutations']==[]


def test_find_only_reads_metadata_even_with_unique_match():
    result=chrome_script({'action':'find','query':'CRM'},[{'id':1,'titles':['CRM']}])
    assert result['result']['status']=='matches'
    assert result['mutations']==[]
