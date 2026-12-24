"""Offline UI regression test. Run from decomp-lab with optional Playwright + Chromium.

    python tests/ui/check_review.py acceptance
    python tests/ui/check_review.py /path/to/report --chrome /path/to/google-chrome

The browser receives only the embedded report. Neither model calls nor submitted
programs are executed. No screenshots or regenerated exports are written.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright


# Check the same controls a reader uses. Execute the comparison in the browser
# to avoid sending potentially large response bodies across the automation API.
CHECK_RUN = """
(row) => {
  const sel=s=>document.querySelector(s);
  const fail=msg=>{throw Error([row.method,row.task,row.repetition,msg].join('/'))};
  function pick(key,value) {
    const select=sel('[data-pick="'+key+'"]');
    if(!select && key==='rep' && value===1) return;
    if(!select) fail('missing '+key);
    select.value=String(value);
    select.dispatchEvent(new Event('change',{bubbles:true}));
  }
  function click(key,value) {
    const el=sel('[data-act="'+key+'"][data-value="'+value+'"]');
    if(!el) fail('missing '+key+' '+value);
    el.click();
  }
  pick('task',row.task);
  pick('rep',row.repetition??1);
  click('method',row.method);
  const reader=()=>sel('.reader pre')?.textContent;
  if(sel('.steps-head .counter')?.textContent!==String(row.calls.length)) fail('step count');
  for (const [i,c] of row.calls.entries()) {
    click('step',i);
    const expect={
      system:c.request.messages[0].content,
      user:c.request.messages[1].content,
      raw:c.request,response:c.response
    };
    if(c.scope) expect.scope=c.scope;
    if(c.budget) expect.budget=c.budget;
    const toolKeys=['tools','tool_choice','parallel_tool_calls'];
    const fields=Object.entries(c.request).filter(([name])=>name!=='messages');
    for(const [tab,isTool] of [['tools',true],['params',false]]) {
      const f=fields.filter(([name])=>toolKeys.includes(name)===isTool);
      if(f.length) expect[tab]=Object.fromEntries(f);
    }
    for(const [k,v] of Object.entries(expect)){
      click('tab',k);
      const actual=reader();
      if(typeof v==='string' ? v!==actual : JSON.stringify(v)!==JSON.stringify(JSON.parse(actual)))
        fail('step '+i+' '+k);
    }
    if(c.sent===false && !sel('.request-error')) fail('unissued request');
  }
  if(row.observation?.conflicts?.length) {
    const detail=sel('.arch .conflict');
    if(!detail)fail('flow conflict');
    detail.open=true;
    const link=detail.querySelector('[data-act="evidence"]');
    link.click();
    const index=row.observation.conflicts[0].first;
    if(reader()!==JSON.stringify(row.calls[index].response,null,2))fail('flow conflict response');
  }
  if(row.artifact) {
    click('step',-1);
    if(reader()!==row.artifact) fail('sealed artifact');
  }
  if(row.modules?.length) {
    click('graph','bindings');
    for(const mod of row.modules) {
      click('module',mod.call_index);
      if(reader()!==row.calls[mod.call_index].request.messages[1].content)
        fail('module '+mod.name);
    }
    click('graph','flow');
  }
  return row.calls.length;
}
"""


# Comparing two runs may involve different numbers, roles or orders of calls.
# Select each side independently and reconstruct the exact content, skipping
# alignment placeholders, to catch even a swapped result or stale tab.
CHECK_PAIR = r"""
({left,right})=>{
  const sel=s=>document.querySelector(s);
  function choose(k,val) {
    const elem=sel('[data-pick="'+k+'"]');
    if(!elem&&k==='rep'&&val===1) return;
    if(!elem) throw Error('missing '+k);
    elem.value=String(val);
    elem.dispatchEvent(new Event('change',{bubbles:true}));
  }
  const click=(act,v)=>sel('[data-act="'+act+'"][data-value="'+v+'"]').click();
  choose('task',right.task);
  choose('rep',right.repetition??1);
  choose('version-method',right.method);
  const evidence=(i,tab,value)=>{
    click('diff-tab',tab);
    const lines=[...document.querySelectorAll('.diffrow pre:nth-child('+(i+1)+'):not(.void)')];
    const actual=lines.map(el=>el.textContent).join('\n');
    if(actual!==value) throw Error([right.task,right.method,i,tab,'changed content'].join('/'));
  };
  for(const [i,r] of [left,right].entries()){
    const panel=sel('[data-revision="'+i+'"]');
    const obs=r.observation;
    for(const [j,item] of (obs?.conflicts||[]).entries()) {
      const detail=panel.querySelectorAll('.conflict')[j];
      if(!detail || !detail.textContent.includes(item.target)) throw Error('missing conflict');
      const declarations=[...detail.querySelectorAll('pre')].map(e=>e.textContent);
      if(declarations[0]!==item.original||declarations[1]!==item.repeated) throw Error('changed declaration');
      const jumps=[...detail.querySelectorAll('[data-act="evidence"]')].map(e=>e.dataset.value);
      if(jumps[0]!=='v'+i+'/'+item.first+'/response'||jumps[1]!=='v'+i+'/'+item.second+'/response') throw Error('conflict step');
    }
    for(const item of [...(obs?.text?.dangling||[]),...(obs?.text?.unknown||[])]){
      if(!panel.textContent.includes(item.node+' → ['+item.target+']')) throw Error('missing text flag');
    }
    if(obs?.python) {
      const p=obs.python;
      for(const [k,n,total] of [['静态引用边',p.referenced,p.declared],['入口可达助手',p.reachable,p.helpers]]) {
        if(!panel.textContent.includes(k+' '+(total?n+' / '+total:'—'))) throw Error(k);
      }
      for(const ref of p.unreferenced) {
        if(!panel.textContent.includes(ref.node+' → '+ref.target)) throw Error('missing unused declaration');
      }
    }
    for(let j=0;j<r.calls.length;j++){
      const c=r.calls[j];
      choose('version-call-'+i,j);
      evidence(i,'system',c.request.messages[0].content);
      evidence(i,'user',c.request.messages[1].content);
      evidence(i,'raw',JSON.stringify(c.request,null,2));
      evidence(i,'response',JSON.stringify(c.response,null,2));
    }
    if(r.artifact) evidence(i,'artifact',r.artifact);
    click('diff-tab','system');
  }
  return left.calls.length+right.calls.length;
}
"""


def check_changes(page, data, width):
    previous = data.get("previous")
    switch = page.locator('nav button[data-value="changes"]')
    if not previous:
        assert switch.count() == 0
        return
    switch.click()
    if data.get("paired_controls_sha256"):
        page.locator('[data-act="paired"]').click()
        assert data["paired_controls_sha256"] in page.locator("#modal").text_content()
        page.keyboard.press("Escape")

    def key(row):
        return row["task"], row["method"], row.get("repetition", 1)

    old = {key(r): r for r in previous["runs"]}
    checked = 0
    for row in data["runs"]:
        pair = dict(left=old[key(row)], right=row)
        checked += page.evaluate(CHECK_PAIR, pair)
        assert_fit(page, (width, "changes", key(row)))
        page.locator('[data-act="version-reset"]').click()
        if page.locator('[data-act="difference"]').count():
            page.locator('[data-act="difference"]').click()
            assert not page.locator(".diffrow:has(pre:not(.plus,.minus,.void))").count()
            page.locator('[data-act="difference"]').click()
        conflict = page.locator(".revision .conflict").first
        if conflict.count():
            conflict.locator("summary").click()
            link = conflict.locator('[data-act="evidence"]').last
        else:
            link = page.locator('.revision [data-act="evidence"]').first
        if link.count():
            side, idx, field = link.get_attribute("data-value").split("/")
            link.click()
            assert page.locator(f'[data-pick="version-call-{side[1:]}"]').input_value() == idx
            assert page.locator('[data-act="diff-tab"][aria-pressed="true"]').get_attribute("data-value") == field
    print(f"{width}px · paired revisions · {checked} requests and responses")


def assert_fit(page, title):
    bad = page.evaluate("""() => {
      const boxes=['html','header','nav','main','.matrix','.heading','.method-card',
        '.top','.row','.between','.arch','.rawfoot','.case','.method','.module-target','.obs','.trail','.revision'];
      return [...document.querySelectorAll(boxes.join(','))]
        .filter(e=>e.clientWidth && e.scrollWidth>e.clientWidth+2)
        .map(e=>[e.className,e.clientWidth,e.scrollWidth]);
    }""")
    assert not bad, (title, bad)


def check(page, data, width):
    page.set_viewport_size(dict(width=width, height=920))

    def view(name):
        page.locator(f'nav button[data-value="{name}"]').click()
        assert_fit(page, (width, name))

    view("matrix")
    assert page.locator(".quadrant").count() == 4
    assert page.locator(".matrix-panel .method-card").count() == len(data["methods"])
    page.locator(".matrix-panel .method-card").first.click()
    steps = 0
    for row in data["runs"]:
        steps += page.evaluate(CHECK_RUN, row)
        assert_fit(page, (width, row["method"], row["task"]))
    view("compare")
    page.locator(".dimensions summary").click()
    assert page.locator(".dimensions tbody tr").count() >= 5
    page.locator('[data-act="swap"]').click()
    if page.locator('[data-act="difference"]').count():
        page.locator('[data-act="difference"]').click()
    check_changes(page, data, width)
    view("audit")
    page.locator(".diagnostics summary").click()
    assert page.locator(".diagnostics tbody tr").count() == len(data["methods"])
    page.locator('[data-act="protocol"]').first.click()
    assert page.locator("#modal").is_visible()
    page.keyboard.press("Escape")
    print(f"{width}px · {len(data['runs'])} records · {steps} complete requests and responses")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("acceptance"))
    parser.add_argument("--chrome", type=Path)
    parser.add_argument("--widths", type=int, nargs="+", default=[1440, 390, 320])
    args = parser.parse_args()
    data = json.loads((args.folder / "review.json").read_text(encoding="utf-8"))
    url = (args.folder / "index.html").resolve().as_uri()
    mac = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    chrome = args.chrome or which("chromium") or which("google-chrome") or (mac if mac.exists() else None)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--disable-background-networking"])
        page = browser.new_page(offline=True)
        page.set_default_timeout(6000)
        errors, external = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda r: external.append(r.url) if r.url.startswith(("https:", "http:")) else None)
        page.goto(url)
        assert json.loads(page.locator("#lab-data").text_content()) == data
        for width in args.widths:
            check(page, data, width)
        assert not errors and not external, (errors, external)
        browser.close()


if __name__ == "__main__":
    main()
