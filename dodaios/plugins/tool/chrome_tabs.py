"""Exact Chrome tab/window control using its native scripting dictionary."""
from __future__ import annotations
import asyncio
import json
import subprocess
import sys
from typing import Any
from dodaios.core.protocols import ToolResult

_SCRIPT = r'''
function run(argv) {
 const r=JSON.parse(argv[0]), app=Application('Google Chrome');
 if (!app.running()) return JSON.stringify({status:'not_running'});
 const norm=s=>String(s).normalize('NFKC').toLocaleLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
 let windows=app.windows().map(w=>({object:w,id:w.id(),count:w.tabs().length}));
 if(r.window_id) windows=windows.filter(w=>w.id===r.window_id);
 if(r.window_choice==='most_tabs' && windows.length) {
  const max=Math.max(...windows.map(w=>w.count));windows=windows.filter(w=>w.count===max);
 }
 const summary=windows.map(w=>({window_id:w.id,tab_count:w.count}));
 if(r.action==='focus_window') {
  if(windows.length!==1) return JSON.stringify({status:'ambiguous_window',windows:summary});
  windows[0].object.index=1;app.activate();
  return JSON.stringify({status:'window_activated',window_id:windows[0].id,tab_count:windows[0].count,verified:false});
 }
 const query=norm(r.query||'');
 if(!query) return JSON.stringify({status:'query_required'});
 const matches=[];
 for(const w of windows) {
  const tabs=w.object.tabs();
  for(let i=0;i<tabs.length;i++) {
   const t=tabs[i],id=t.id(),title=t.title();
   if((!r.tab_id||r.tab_id===id)&&norm(title).includes(query)) matches.push({window_id:w.id,tab_id:id,title:title,index:i+1});
  }
 }
 if(r.action==='find'||matches.length!==1) return JSON.stringify({status:r.action==='find'?'matches':matches.length?'ambiguous_tab':'not_found',windows:summary,matches:matches.slice(0,20)});
 const m=matches[0],w=windows.find(w=>w.id===m.window_id).object;
 w.activeTabIndex=m.index;w.index=1;app.activate();
 return JSON.stringify({status:'tab_activated',window_id:m.window_id,tab_id:m.tab_id,title:m.title,selection_verified:w.activeTab().id()===m.tab_id,verified:false});
}
'''


def run_chrome_action(args: dict[str, Any]) -> dict[str, Any]:
    from dodaios.platform.session_control import macos_session_blocker
    blocked=macos_session_blocker()
    if blocked: raise RuntimeError(blocked)
    result=subprocess.run(['osascript','-l','JavaScript','-e',_SCRIPT,json.dumps(args)],
                          shell=False,check=True,capture_output=True,text=True,timeout=12)
    output=json.loads(result.stdout)
    if not isinstance(output,dict): raise ValueError('Chrome returned an invalid result')
    return output


class ChromeTabsTool:
    name='chrome_tabs'
    risk_tier='monitor'
    description=('Find or activate an existing Google Chrome tab by title, or focus the window with the most tabs. '
                 'Uses native Chrome metadata, no screenshot guessing or tab-search shortcut. '
                 'Use find first when the destination is ambiguous; activate requires one match. '
                 'Never changes the signed-in account, opens a new URL, submits a message or edits a page. '
                 'macOS may ask the user for Automation access to Chrome on first use.')
    schema={'type':'object','properties':{
        'action':{'type':'string','enum':['find','activate','focus_window']},
        'query':{'type':'string','maxLength':200},
        'window_id':{'type':'integer','minimum':1},'tab_id':{'type':'integer','minimum':1},
        'window_choice':{'type':'string','enum':['most_tabs','all']}},
        'required':['action'],'additionalProperties':False}

    async def execute(self,args:dict[str,Any],ctx:Any)->ToolResult:
        if sys.platform!='darwin':return ToolResult(False,None,error='Native Chrome control currently supports macOS only.')
        if args.get('action') not in {'find','activate','focus_window'}:
            return ToolResult(False,None,error='Choose find, activate or focus_window.')
        if args['action']!='focus_window' and not str(args.get('query') or '').strip():
            return ToolResult(False,None,error='A specific tab-title query is required.')
        try:
            output=await asyncio.to_thread(run_chrome_action,args)
            ok=output.get('status') in {'matches','tab_activated','window_activated'}
            return ToolResult(ok,output,error=None if ok else 'The requested Chrome target was not uniquely resolved. Use the returned candidates; no activation was performed.')
        except subprocess.CalledProcessError as exc:
            message=str(exc.stderr or '')
            if '-1743' in message or 'not authorized' in message.lower():
                return ToolResult(False,{'status':'needs_user_permission'},error='macOS Automation access to Google Chrome is required. Approve the system prompt; if previously denied, enable Google Chrome under Dodaios in Privacy & Security > Automation. No permission was changed by the tool.')
            return ToolResult(False,None,error='Chrome native control failed: '+message[-400:])
        except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired) as exc:
            return ToolResult(False,{'retry_safe':False},error=str(exc))
