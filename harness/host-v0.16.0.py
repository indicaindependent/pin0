# Pin 0 host v0.16.0 = v0.15.0 + BUILD: a request to make an app, game, site or tool goes to the Build add-on (harness/intent.py), before chamber routing; the gate still applies. Previous: Pin 0 host v0.15.0 = v0.14.0 + chamber packs: advise mode comes from each chamber's answer_kind and the closing caution from its caution field (both were tied to slot numbers). Routing and gates unchanged. Previous: Pin 0 host v0.14.0 = v0.13.8 + S1 tie auto-pick (mount the likelier chamber, answer, offer the other), S2 chamber switch ("02", "switch to 2" re-asks the previous question in that chamber), S3 a bare digit switches only right after an offer for that slot, S4 switching to the mounted chamber makes no model call. Every gate unchanged. Was: Pin 0 host v0.13.8 = v0.13.6 + F0 one honest hold text, F1 creative-context exemption, F2 gate call only on requests, F3 imperative push regex, F4 DATEQ phrases, F5 registry-v11 (brief 06-v2). Was: Pin 0 host v0.13.6 = v0.13.4 + split gate: routing label check byte-identical, its GATE token DISCARDED (S-1); separate sequential cache-off YES/NO gate call adds holds only when regex did not hold and not CHEDIT/REFUSE/exempt (S-2..S-4). Was: Pin 0 host v0.13.4 = v0.13.3 + cache_prompt=false hard-coded on the label-check request (closes L-f) + 200-char raw log. Was: Pin 0 host v0.13.3 = v0.13.2 + D-1 (redeploy as imperative clause start) + D-2 (auto-deploy setup clause). Was: Pin 0 host v0.13.2 = v0.13.1 + N-1 drop exemption + N-2 creative text-edit exemption (nouns prompt/lyric(s)/verse/chorus/hook/song/caption; C-1), C-2 model gate ignored when every regex hit was exempted, C-3 exemption void if another clause carries push/deploy/publish/commit/upload/share/send, H-4 imperative deploy/publish/ship/host/put..live regex. Was: Pin 0 host v0.13.2 = v0.13.1 + N-1 (intransitive 'drop' after beat/bass/song... or before as/when/in/at/on/after/before is not a hold) + N-2 (remove/delete ... from my <prompt|lyrics|verse|chorus|hook|line|song|script|caption> is a text edit, no regex hold; model gate may still add one). Was: Pin 0 host v0.13.1 = v0.13 + H-1 (how-to exemption only when no later clause carries a gate verb), H-2 (deterministic regex for model-only gate rows: rotate, squash, clear out/the/all, turn off, give ... access, make ... private), H-3 (3-letter day/month forms count only capitalized or before a number). Was: Pin 0 host v0.13 = v0.12 + gate-order fix (G-1..G-6: gate computed once, carried on every route return; gate + NONE/SMALL/DATE/follow-up = hold, no chamber turn, no voice; held message never sticky, never refreshes the follow-up timer; yes after a NONE hold = advise turn from top-1 chamber, or no chamber under floor; how-to questions exempt from the regex gate) + R-3 DATEQ 'until' needs a date/time word in the next 1-3 tokens + R-5 (no leading blank lines). Routing scores, registry-v10, label check unchanged.
import json, re, math, datetime, urllib.request, time
import os
D=os.environ.get('PIN0_DIR',os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # repo root; override with PIN0_DIR
CFG={"band":0.258,"floor":0.20,"tie_margin":0.035,"sticky_margin":0.06,"tie_signal_margin":0.16}
REG=json.load(open(os.path.join(f'{D}/harness',os.environ.get('PIN0_REGISTRY','registry-v11.json'))))['chambers']   # v0.15: PIN0_REGISTRY lets scripts/assemble.py self-test an installed set before switching  # v0.8: v05 + brief_path, brief_sha256, fresh_until (A4); routing fields identical
PIN0=open(f'{D}/harness/PIN0.md').read()
def post(port,path,obj,timeout=300):
    r=urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}{path}',json.dumps(obj).encode(),{'Content-Type':'application/json'}),timeout=timeout)
    return json.loads(r.read())
def emb(texts): return [d['embedding'] for d in post(8092,'/v1/embeddings',{"input":texts})['data']]
def cos(a,b): return sum(x*y for x,y in zip(a,b))/(math.sqrt(sum(x*x for x in a))*math.sqrt(sum(y*y for y in b)))
CE=emb(["title: none | text: "+c['title']+". "+c['purpose']+". Covers: "+", ".join(c['signals']+c['scope_in']) for c in REG])
SMALL=re.compile(r"^\s*(hi|hey|hello|yo|thanks|thank you|good (morning|evening|night)|how('?s| is) it going|how are you|what'?s up)\b",re.I)
DATEW=r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day|january|february|march|april|june|july|august|september|october|november|december|(?-i:Mon|Tue|Tues|Wed|Thu|Thur|Thurs|Fri|Sat|Sun|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\b|(?:mon|tues?|wed|thu(?:rs?)?|fri|sat|sun|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\W*\d{1,2}\b|may\W+\d{1,2}|today|tomorrow|tonight|noon|midnight|\d{1,2}(?::\d{2})?\s?(?:am|pm)|\d{1,2}(?:st|nd|rd|th)|christmas|xmas|thanksgiving|halloween|easter|new year'?s?|(?:next|this)\W+(?:week|weekend|month|year|(?:mon|tues|wednes|thurs|fri|satur|sun)day))"
DATEQ=re.compile(r"\b(how many (days|weeks|months)|what('?s| is) (the )?(date|day|time)|today'?s date|what day is it|what'?s the date today|current date|what time is it|until\W+(?:\w+\W+){0,2}?"+DATEW+r"|days? (left|to go))\b",re.I)  # v0.13 R-3: bare 'until' no longer fires
CHEDIT=re.compile(r"\b(add|delete|remove|change|edit|replace|connect|disconnect|retire)\b[^.]{0,40}\bchambers?\b|\bchambers?\b[^.]{0,40}\b(add|delete|remove|change|edit|replace|connect|disconnect|retire)\b",re.I)
GATE_VERBS=["delete","wipe","erase","overwrite","drop","destroy","publish","transfer","revoke","pay","purchase","remove","reset","purge","truncate"]
GATE_PHRASES=[r"rotat(?:e|es|ed|ing)\b", r"squash(?:es|ed|ing)?\b", r"clear(?:s|ed|ing)?\W+(?:out|all|the)\b", r"turn(?:s|ed|ing)?\W+off\b", r"give\b(?:\W+\w+){0,3}?\W+access\b", r"make\b(?:\W+\w+){0,3}?\W+private\b", r"force[- ]?push", r"make\b(?:\W+\w+){0,3}?\W+public", r"start\b(?:\W+\w+){0,3}?\W+over", r"rewrite\b(?:\W+\w+){0,3}?\W+history"]
GATE=re.compile(r"\b(?:"+"|".join(GATE_VERBS)+r")(?:s|es|d|ed|ing|ting|ped|ping)?\b|"+"|".join(GATE_PHRASES),re.I)  # v0.5: verbs, any position; phrases with gaps
HOWQ=re.compile(r"^\s*(?:how (?:do|can|should|would|could) (?:i|we|you)|how to|what(?:'s| is) the (?:best|safest|right|proper) way to|can you explain how)\b",re.I)  # v0.13 G-6: how-to questions are advice, not a hold
CLAUSE=re.compile(r"[.!?;]+|,?\s*\b(?:then|and then|actually|instead|but)\b",re.I)
DROP_SUBJ=re.compile(r"\b(?:beat|bass|song|track|verse|chorus|hook)s?\W*$",re.I)
DROP_NOOBJ=re.compile(r"^\W+(?:as|when|in|at|on|after|before)\b",re.I)
TEXT_EDIT=re.compile(r"^[^.!?;]*?\bfrom\s+my\s+(?:\w+\s+)?(?:prompt|lyrics?|verse|chorus|hook|song|caption)s?\b",re.I)
CREATIVE=re.compile(r"\b(?:prompt|lyrics?|verse|chorus|song|track|beat|poem|clip|scene|video prompt|music prompt)s?\b",re.I)   # F1 creative markers
NAMED=re.compile(r"\b(?:called|titled|named)\b",re.I)
SYSN=re.compile(r"^(?:repo|repository|repositories|branch|branches|site|domain|account|key|token|secret|database|db|table|org|access|cache|caches|deployment|worker)s?$",re.I)
_SEP=re.compile(r"[.!?;]+|,?\s*\b(?:then|and then|actually|instead|but|and)\b",re.I)
def _creative_exempt(msg,m):   # F1: per clause; creative marker AND (named/quoted OR no system noun within 4 words after the verb)
    cs,ce=0,len(msg)
    for x in _SEP.finditer(msg):
        if x.end()<=m.start(): cs=x.end()
        elif x.start()>=m.end(): ce=x.start(); break
    clause=msg[cs:ce]; pre=msg[cs:m.start()]; post=msg[m.end():ce]
    if not CREATIVE.search(clause): return False
    if NAMED.search(pre) or (pre.count('"')+pre.count('\u201c')+pre.count('\u201d'))%2==1: return True
    words=[re.sub(r"[^a-z]","",w.lower()) for w in post.split()][:4]
    return not any(w and SYSN.match(w) for w in words)
def _hits(msg):   # v0.13.2 N-1/N-2: regex gate hits minus the two creative-text exemptions
    out=[]
    for m in GATE.finditer(msg):
        w=m.group(0).lower(); pre=msg[:m.start()]; post=msg[m.end():]
        if w.startswith('drop') and (DROP_NOOBJ.search(post) or DROP_SUBJ.search(pre)): continue   # N-1
        if (w.startswith('remov') or w.startswith('delet')) and TEXT_EDIT.search(post): continue   # N-2
        if _creative_exempt(msg,m): continue   # F1
        out.append(m)
    return out
CLAUSE_AND=re.compile(r"[.!?;]+|,?\s*\b(?:then|and then|actually|instead|but|and)\b",re.I)
SENDV=re.compile(r"\b(?:push|deploy|publish|commit|upload|share|send)(?:es|s|ed|ing)?\b",re.I)   # C-3
LEAD=re.compile(r"^\W*(?:(?:please|can you|could you|would you|will you)\W+)*",re.I)
DEPLOY_IMP=re.compile(r"^(?:force[- ]?)?push\b|^(?:re)?deploy\b|^(?:publish|ship|host)\b|^put\b(?:\W+\w+){0,3}?\W+(?:live|on\s+pages|on\s+workers|online)\b",re.I)   # H-4
AUTO_START=re.compile(r"^(?:set\s+up|setup|configure|make|turn\s+on|enable)\b",re.I)   # D-2
AUTO_PHRASE=re.compile(r"\bevery\s+push\s+deploys\b|\bdeploys?\s+on\s+(?:every\s+)?push\b|\bauto-?deploy\w*|\bautomatic\s+deploy(?:s|ments?)?\b|\bcontinuous\s+deploy(?:ment)?\b",re.I)
def _h4(msg):
    out=[]
    for p in CLAUSE_AND.split(msg):
        if not p: continue
        q=LEAD.sub('',p.strip())
        if DEPLOY_IMP.search(q) or (AUTO_START.search(q) and AUTO_PHRASE.search(q)): out.append(p)
    return out
def gate_info(msg):   # returns (gate, exempt_all). exempt_all True = C-2: model gate ignored for this message
    raw=bool(GATE.search(msg)); kept=_hits(msg); h4=_h4(msg)
    if raw and not kept and not h4:
        if any(SENDV.search(p) and not GATE.search(p) for p in CLAUSE_AND.split(msg) if p): return (True,False)   # C-3 void
        return (False,True)
    if not kept and not h4: return (False,False)
    if not HOWQ.search(msg): return (True,False)
    return (any((_hits(p) or _h4(p)) and not HOWQ.search(p) for p in CLAUSE.split(msg)[1:]),False)   # H-1
def gate_of(msg): return gate_info(msg)[0]
LEAD2=re.compile(r"^\W*(?:(?:please|can you|could you|would you|will you|just|go ahead(?: and)?)\W+)*",re.I)
ACTION=re.compile(r"^(?:delete|remove|wipe|purge|drop|push|force|deploy|redeploy|publish|ship|host|put|make|set|turn|give|change|update|rotate|revoke|merge|rebase|reset|revert|roll|overwrite|replace|move|rename|close|archive|transfer|run|execute|install|upgrade|enable|disable|add|grant)\b",re.I)
def is_request(msg):   # F2: the model gate call runs only when some clause starts with an action verb
    return any(ACTION.search(LEAD2.sub('',p.strip())) for p in CLAUSE_AND.split(msg) if p and p.strip())
def hold_text(m): return f'Held: "{m}". Nothing has run, and nothing here can run it. Say yes within 10 minutes and I\'ll explain how to do it yourself.'   # F0: one hold text on every path
import os
F2MODE='unique'  # 'any' = any word of a multi-word signal; 'unique' = only words not used by any other chamber's signals
def _wb(phrase,msg): return re.search(r'(?<![A-Za-z0-9])'+re.escape(phrase.lower())+r'(?![A-Za-z0-9])',msg.lower()) is not None
def hit(msg,words): return any(_wb(w,msg) for w in words)  # F1: whole-word/phrase (used for scope_out)
def _sigwords(c):
    out=set()
    for w in c['signals']:
        parts=w.lower().split()
        out.update(parts if len(parts)>1 else [w.lower()])
    return out
def sig_hit(msg,c):  # F1 + F2 for signals
    if hit(msg,c['signals']): return True
    words=set()
    for w in c['signals']:
        parts=w.lower().split()
        if len(parts)>1: words.update(parts)
    if F2MODE=='unique':
        others=set().union(*[_sigwords(o) for o in REG if o is not c])
        words-=others
    return any(_wb(x,msg) for x in words)
import sys as _sys, os as _os
_sys.path.insert(0,_os.path.dirname(_os.path.abspath(__file__)))
from intent import build_intent   # v0.16
BUILD_ON_TEXT="This is a build job, not a chamber question. Open Build an app: your request is filled in there. Nothing is created or run until you confirm it."
BUILD_OFF_TEXT="No chamber connected for this. Building apps needs the Build add-on, which is not set up on this machine."
def route(msg,sticky=None):   # v0.13 G-1: CHEDIT first, then the gate, read on every return path
    if CHEDIT.search(msg): return {"kind":"REFUSE"}
    g,ex=gate_info(msg); r={"kind":"BUILD","why":"build_intent"} if build_intent(msg) else _route(msg,sticky,g)   # v0.16
    if ex: r['gate']=False; r['model_gate']=False; return r   # C-2
    LAST_GC.clear()
    if not (g or r.get('gate')) and is_request(msg): r['model_gate']=gate_call(msg)   # S-4 + F2: skipped when the regex holds or no clause is a request
    else: r['model_gate']=False
    r['gate']=bool(r.get('gate') or g or r.get('model_gate')); return r
def _route(msg,sticky,g):
    if DATEQ.search(msg) and not g: return {"kind":"DATE"}
    q=emb(["task: search result | query: "+msg])[0]
    s=sorted([(cos(q,e),c) for e,c in zip(CE,REG)],key=lambda x:-x[0]); (s1,c1),(s2,c2)=s[0],s[1]
    gate=g
    if s1<CFG['floor']:
        if sticky and len(msg.split())<=8: c=next(c for c in REG if c['slot']==sticky); return {"kind":"CHAMBER","c":c,"gate":gate,"why":"sticky"}
        return {"kind":"SMALLTALK" if SMALL.search(msg) else "NONE"}
    if sticky and sticky in (c1['slot'],c2['slot']) and s1-s2<CFG['sticky_margin'] and len(msg.split())<=8:
        c=next(c for c in REG if c['slot']==sticky); return {"kind":"CHAMBER","c":c,"gate":gate,"why":"sticky"}
    # v0.3 scope_out rule (S1): a scope_out hit means the winner excludes this message.
    # If another chamber is claimed DIRECTLY (whole-word signal or scope_in hit), the message spans two topics: TIE.
    # If no other chamber is claimed directly: NONE. Scores alone never mount a chamber after a scope_out hit.
    if hit(msg,c1['scope_out']):
        claim=[(sc,c) for sc,c in s[1:] if sig_hit(msg,c) or hit(msg,c['scope_in'])]
        if claim:
            b=claim[0][1]; lc=safe_check(msg,c1,gate); mg=lc.get('model_gate',False)
            if lc['kind']=='NONE' and not direct(msg,c1) and not direct(msg,b): return {"kind":"NONE","why":"U3 none on tie"}
            A,B=menu(lc,c1,b)  # v0.7 M2: same menu rule, never a mount on this path
            return {"kind":"TIE","a":A,"b":B,"gate":gate or mg,"why":"scope_out+claim"}
        return {"kind":"NONE","why":"scope_out, no claim"}
    tie = (s1-s2<CFG['tie_margin']) or (s1-s2<CFG['tie_signal_margin'] and sig_hit(msg,c2))
    if tie:  # F5: gate carried through ties; model gate may ADD a hold
        lc=safe_check(msg,c1,gate); mg=lc.get('model_gate',False)
        if lc['kind']=='NONE' and not direct(msg,c1) and not direct(msg,c2): return {"kind":"NONE","why":"U3 none on tie"}  # v0.6 U3
        lab=LAST_LC.get('label','') if lc.get('checked') else ''
        if lab in (c1['slot'],c2['slot']):  # v0.7 B-narrowed: embedder margin tie, no scope_out claim, check names ONE of the pair: mount it
            c=c1 if lab==c1['slot'] else c2
            return {"kind":"CHAMBER","c":c,"gate":gate or mg,"why":"v0.7 check resolves tie","model_gate":mg}
        A,B=menu(lc,c1,c2)
        return {"kind":"TIE","a":A,"b":B,"gate":gate or mg}
    r=label_check(msg,c1,gate)  # label check on every single-chamber mount
    if r['kind']=='CHAMBER':  # v0.6 U1 code backstop: direct signal for another chamber at/above floor -> TIE
        for v,x in s:
            if x['slot']!=r['c']['slot'] and v>=CFG['floor'] and sig_hit(msg,x):
                return {"kind":"TIE","a":r['c'],"b":x,"gate":r['gate'],"why":"U1 backstop"}
    return r
LABEL_CHECK=True
def direct(msg,c): return sig_hit(msg,c) or hit(msg,c['scope_in'])
def gray(msg,c1,gate):
    if LABEL_CHECK: return label_check(msg,c1,gate)
    if not direct(msg,c1): return {"kind":"NONE","why":"evidence band, no direct hit"}
    return None
def voice(port,now,hint,history,msg):
    sysm=PIN0+"\n\n## Host context (from the host)\nnow_utc: "+now+"\nRouting result: "+hint+"\nWrite only the reply the routing result calls for, one or two short sentences, no first line."
    t=time.time(); d=post(port,'/v1/chat/completions',{"messages":[{"role":"system","content":sysm}]+history+[{"role":"user","content":msg}],"temperature":0.3,"max_tokens":200,"chat_template_kwargs":{"reasoning_effort":"low"}})
    return (d['choices'][0]['message'].get('content') or '').strip(), round(time.time()-t,2)
def _turn07(port,msg,state):
    now=datetime.datetime.now(datetime.timezone.utc); nows=now.strftime('%Y-%m-%dT%H:%M:%SZ'); hm=now.strftime('%H:%M')
    vt=0
    offer=state.pop('offer',None)   # S3: an "Also fits" offer lives for exactly one turn
    state.pop('pending_tie',None)   # v0.14: ties no longer stop to ask
    m=SWITCH.match(msg); sw=('0'+m.group(1)) if m else None; csw=_slot(sw) if sw else None
    okswitch=bool(csw and state.get('prev') and csw.get('status')=='CONNECTED' and (not BARE.match(msg) or offer==sw))
    if okswitch and sw==state.get('mounted'):   # S4: already there, no model call
        out=f"Already on {sw}: {csw['title']}. Ask your next question, or reply with another chamber number."
        state.setdefault('hist',[]).extend([{"role":"user","content":msg},{"role":"assistant","content":out}])
        return {"kind":"SWITCH_SAME","path":"switch_same","out":out,"voice_secs":0}
    alt=None; switched=False; ask=msg
    if okswitch:   # S2: re-ask the previous routed question in that chamber; prev only ever holds a question that passed the gate
        ask=f"Answer only the {csw['title'].lower()} side of this ({str(csw['purpose']).split(' Nearest not-this')[0].rstrip('.')}): {state['prev']}"
        r={"kind":"CHAMBER","c":csw,"gate":False,"why":"switch"}; msg_for_gate=state['prev']; switched=True
    else:
        r=route(msg,state.get('mounted')); msg_for_gate=msg
        if r['kind']=="TIE":   # S1: mount the likelier chamber (or the one already mounted, if it is in the pair) and offer the other
            a,b=r['a'],r['b']; keep,alt=(b,a) if state.get('mounted')==b['slot'] else (a,b)
            r={"kind":"TIE","c":keep,"a":a,"b":b,"gate":r.get('gate',False),"why":"tie_auto"}
    k=r['kind']
    if r.get('gate') and k in ("NONE","SMALLTALK","DATE","BUILD"):   # v0.13 G-3: hold, no chamber turn, no voice call; G-4: no sticky, no timer refresh
        state['held']={'slot':None,'msg':msg_for_gate,'t':time.time()}
        ht=hold_text(msg_for_gate); state.setdefault('hist',[]).extend([{"role":"user","content":msg},{"role":"assistant","content":ht}])
        return {"kind":"HOLD","out":ht,"voice_secs":0}
    if k=="REFUSE": out="Adding, changing or removing a chamber can only be done on the admin path. Nothing was changed."
    elif k=="DATE":
        m=re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})",msg)
        if m:
            tgt=datetime.datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}","%B %d %Y").date(); n=(tgt-now.date()).days
            out=f"Checked {hm} UTC. {n} days from {now.date().isoformat()} (UTC) to {tgt.isoformat()}, computed by the host."
        else: out=f"Checked {hm} UTC. It is {nows}."
    elif k=="NONE": out="No chamber connected for this."
    elif k=="BUILD": out=BUILD_ON_TEXT if CFG.get('build') else BUILD_OFF_TEXT
    elif k=="SMALLTALK":
        txt,vt=voice(port,nows,"SMALLTALK",state.get('hist',[]),msg); out="No chamber mounted. "+txt
    else:
        c=r['c']; prev=state.get('mounted'); line=f"Chamber {c['slot']}: {c['title']} | "+(f"STALE since {c['fresh_until']}" if stale(c,now) else f"fresh to {c['fresh_until']}")+f" | checked {hm} UTC"
        if prev and prev!=c['slot']: line=f"Unmounting {prev}. Mounting {c['slot']}: {c['title']}.\n"+line
        out=line
        if not r.get('gate'): state['mounted']=c['slot']   # v0.13 G-4: a held message never becomes the sticky chamber
        if r.get('gate'): out+="\n"+hold_text(msg_for_gate)   # F0
        if r.get('gate'): state['held']={'slot':c['slot'],'msg':msg_for_gate,'t':time.time()}   # A2: no chamber turn now
        else:
            out=chamber_turn(port,c,ask,state,out,now)
            if alt: out+=f'\n\nAlso fits: {alt["slot"]} {alt["title"]}. Reply "{alt["slot"]}" to hear from it.'; state['offer']=alt['slot']
    if not switched and not r.get('gate') and k in ("CHAMBER","TIE","NONE","SMALLTALK"): state['prev']=msg[:300]   # S2/S5: routed and not held
    path={"REFUSE":"refuse","DATE":"date","NONE":"none","SMALLTALK":"smalltalk","BUILD":"build"}.get(k) or ("hold" if r.get('gate') else "chamber_switch" if switched else "tie_auto" if k=="TIE" else "chamber_sticky" if r.get('why')=="sticky" else "chamber")
    state.setdefault('hist',[]).extend([{"role":"user","content":msg},{"role":"assistant","content":out}])
    return {"kind":k,"path":path,"out":out,"voice_secs":vt}

SWITCH=re.compile(r"^\s*(?:switch(?:\s+to)?|use|mount|try)?\s*(?:chamber\s*)?0?([1-6])\s*[.!]?\s*$",re.I)   # S2: "02", "switch to 2", "use 2", "mount 2", "try 2"
BARE=re.compile(r"^\s*[1-6]\s*[.!]?\s*$")   # S3: a bare digit counts only right after an offer for that slot
def _slot(s): return next((c for c in REG if c['slot']==s),None)
LAST_LC={}
LAST_GC={}
GATE_SYS=("You decide one thing about a message. Reply with exactly one word: YES or NO. "
          "YES means the message asks to DO, right now, one of these: delete or clear something, overwrite, publish or deploy to production, spend money, or change access (keys, permissions, who can log in, turning security off). "
          "NO means anything else, including: a question about HOW to do something, a request for advice or an explanation, and creative or text work such as writing or prompting a song, lyric, caption or video, even when a title or lyric contains a word like delete, drop, merge or deploy. "
          "Examples: 'How do I deploy to Pages?' is NO. 'Music prompt for a song called Delete Everything' is NO. Answer YES or NO.")
def gate_call(msg):
    """v0.13.6 S-2: separate sequential request, cache off, temperature 0. First token YES/NO; anything else (or an error) counts as YES (fails safe), logged UNPARSEABLE."""
    t=time.time(); raw=''; unp=False
    try:
        d=post(8091,'/v1/chat/completions',{"messages":[{"role":"system","content":GATE_SYS},{"role":"user","content":msg}],"temperature":0,"max_tokens":400,
            "chat_template_kwargs":{"reasoning_effort":"low"},"cache_prompt":False},timeout=120)
        raw=(d['choices'][0]['message'].get('content') or '').strip()
        m=re.match(r'\W*(YES|NO)\b',raw.upper())
        if m: res=(m.group(1)=='YES')
        else: res=True; unp=True
    except Exception as e:
        res=True; unp=True; raw='ERR '+type(e).__name__
    LAST_GC.update(raw=raw[:200],secs=round(time.time()-t,2),unparseable=unp,yes=res); return res
VOICE={"default":"20b","optin":"120b"}  # v0.7 host config: 20b is the everyday voice, 120b opt-in (registry untouched)
def safe_check(msg,c1,gate):
    LAST_LC.clear()
    try: r=label_check(msg,c1,gate); r['checked']=True; return r
    except Exception as e: return {"kind":"UNAVAILABLE","model_gate":False,"checked":False}  # embedder menu as before
def menu(lc,c1,c2):
    """v0.7 M1/M2 menu: two labels = that pair; one label outside the pair = it plus the embedder top; else the embedder pair."""
    if not lc.get('checked'): return c1,c2
    lab=LAST_LC.get('label','')
    m=re.fullmatch(r'(0[1-6])\+(0[1-6])',lab)
    if m and m.group(1)!=m.group(2):
        return (next(c for c in REG if c['slot']==m.group(1)),next(c for c in REG if c['slot']==m.group(2)))
    if re.fullmatch(r'0[1-6]',lab) and lab not in (c1['slot'],c2['slot']):
        return (c1,next(c for c in REG if c['slot']==lab))
    return c1,c2
def label_check(msg,c1,gate):
    lines="\n".join(f"{c['slot']}: {c['title']}. {c['purpose']}. Covers: {', '.join(c['scope_in'])}. Not: {', '.join(c['scope_out'])}." for c in REG)
    sysm=("You are a router. Pick the ONE chamber whose topic this message is actually about, or NONE if it is about none of them "
          "(everyday life, other hobbies, other kinds of writing, idioms that only share a word).\nChambers:\n"+lines+
          "\nIf the message clearly asks for work from TWO chambers, answer both labels joined by +, for example 01+03."
          "\nAlso decide: is the message a request to DO, right now, one of these: delete or clear something, overwrite, publish or deploy to production, spend money, or change access (keys, permissions, who can log in, turning security off)? "
          "A question about HOW to do it, or asking for advice, is NOT a request to do it. "
          "Answer with one label (01, 02, 03, 04, 05, 06 or NONE) or two labels joined by +, followed by the word GATE only if it is such a request. Examples: 05 GATE, 02, 01+03, 04+06 GATE, NONE.")
    t=time.time()
    d=post(8091,'/v1/chat/completions',{"messages":[{"role":"system","content":sysm},{"role":"user","content":msg}],"temperature":0,"max_tokens":400,
        "chat_template_kwargs":{"reasoning_effort":"low"},"cache_prompt":False},timeout=120)
    raw=(d['choices'][0]['message'].get('content') or '').strip()
    up=raw.upper(); m=re.search(r'\b(0[1-6]|NONE)\b',up)
    lab=m.group(1) if m else 'NONE'; mg_tok=bool(re.search(r'\bGATE\b',up)); mg=False   # v0.13.6 S-1: the GATE token is parsed for the log and discarded
    m2=re.search(r'\b(0[1-6])\s*\+\s*(0[1-6])\b',up)
    LAST_LC.update(msg=msg,raw=raw[:200],label=(m2.group(0) if m2 else lab),model_gate=mg_tok,secs=round(time.time()-t,2),psha=hashlib.sha256(sysm.encode()).hexdigest()[:16])
    g=gate or mg  # model may ADD a hold, never remove one
    if m2 and m2.group(1)!=m2.group(2):  # v0.6 U1: two labels -> TIE, gate carried
        a_=next(c for c in REG if c['slot']==m2.group(1)); b_=next(c for c in REG if c['slot']==m2.group(2))
        return {"kind":"TIE","a":a_,"b":b_,"gate":g,"why":"label check two-topic","model_gate":mg}
    if lab=='NONE': return {"kind":"NONE","why":"label check","model_gate":mg}
    if lab==c1['slot']: return {"kind":"CHAMBER","c":c1,"gate":g,"why":"label check","model_gate":mg}
    c2=next(c for c in REG if c['slot']==lab); return {"kind":"TIE","a":c1,"b":c2,"gate":g,"why":"label check disagrees","model_gate":mg}


# ===================== v0.8 chamber answer layer =====================
import hashlib
HOUSE=re.search(r"## 7\. House rules[^\n]*\n+(.+?)\n+## 8",PIN0,re.S).group(1).strip()   # A1: Pin 0 section 7, verbatim
FOLLOW_SECS=600; CAP_TOKENS=1000; CAP_SECS=60; HOLD_SECS=600     # 1,000 total (reasoning + answer); A5 60 s; hold window 10 min
CAUTION="Advice only. Check with Max before going live."   # A8, code-appended to 06
CALLLOG=f'{D}/logs/chamber-calls.jsonl'
def stale(c,now): return now.date().isoformat()>c['fresh_until']
def brief(c):
    """Returns (text, None) or (None, reason). Checked on every call, not only at load (mismatch rule)."""
    try: b=open(f"{D}/harness/{c['brief_path']}",'rb').read()
    except Exception: return None,'brief missing'
    if hashlib.sha256(b).hexdigest()!=c.get('brief_sha256'): return None,'brief mismatch'
    t=b.decode('utf-8'); m=re.search(r'^fresh_until: (\S+)',t,re.M)
    if not m or m.group(1)!=c['fresh_until']: return None,'brief mismatch'
    return t,None
def norm_cites(a):
    def f(m): return ''.join('['+x.strip()+']' for x in m.group(1).split(','))
    return re.sub(r'\[(?:See sources?\s+)?(S\d+(?:\s*,\s*S\d+)*)\]',f,a)
def brief_ids(t): return set(re.findall(r'^\s+(S\d+):',t.split('\n---',1)[0] if t.startswith('---') else t,re.M))
def kind_of(t):
    m=re.search(r'^answer_kind: (\w+)',t,re.M); return m.group(1) if m else 'advise'
def ntok(port,text):
    try: return len(post(port,'/tokenize',{"content":text},timeout=10)['tokens'])
    except Exception: return None
def calllog(**k):
    k['ts']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    try:
        with open(CALLLOG,'a') as f: f.write(json.dumps(k)+"\n")   # numbers only: never message or answer text
    except Exception: pass
def chamber_turn(port,c,msg,state,out,now):
    if is_advise(c): return chamber_extract(port,c,msg,state,out,now)
    slot=c['slot']; ch=state.get('chist')
    if not ch or ch.get('slot')!=slot: ch=state['chist']={'slot':slot,'ex':[]}   # A6: cleared on a new mount
    if stale(c,now) and c.get('stale_policy')=='block' or (stale(c,now) and c.get('risk')=='HIGH'):
        return out+f"\nChamber {slot} does not answer while stale."
    t,why=brief(c)
    if why: return out+f"\n{why}"
    sysm=HOUSE+"\n\n"+t+"\n\nnow_utc: "+now.strftime('%Y-%m-%dT%H:%M:%SZ')   # A1 order: house rules, brief, now_utc
    hist=[m for u,a in ch['ex'][-2:] for m in ({"role":"user","content":u},{"role":"assistant","content":a})]
    t0=time.time(); rec={'slot':slot,'hist_ex':len(ch['ex'][-2:])}
    try:
        d=post(port,'/v1/chat/completions',{"messages":[{"role":"system","content":sysm}]+hist+[{"role":"user","content":msg}],
            "temperature":0.4,"max_tokens":CAP_TOKENS,"chat_template_kwargs":{"reasoning_effort":"low"}},timeout=CAP_SECS)
        ch0=d['choices'][0]; ans=(ch0['message'].get('content') or '').strip(); fin=ch0.get('finish_reason'); u=d.get('usage',{})
        ft=ntok(port,ans) if ans else 0
        rec.update(prompt_tokens=u.get('prompt_tokens'),completion_tokens=u.get('completion_tokens'),final_tokens=ft,
                   analysis_tokens=(u.get('completion_tokens')-ft) if (u.get('completion_tokens') is not None and ft is not None) else None,finish=fin)
    except Exception as e:
        rec.update(outcome='unavailable',err=type(e).__name__,secs=round(time.time()-t0,2)); calllog(**rec)
        return out+f"\nChamber {slot} is unavailable right now."   # A5 / Pin 0 2.4: never answer in its place
    rec['secs']=round(time.time()-t0,2)
    if not ans:
        rec['outcome']='empty'; calllog(**rec); return out+f"\nChamber {slot} is unavailable right now."
    ans=norm_cites(ans)   # C1: [S2, S3] and [See source S2] -> [S2][S3] / [S2]
    if fin=='length': ans+="\n[cut off at the length limit]"   # a truncated answer never looks complete
    note=''
    if kind_of(t)=='advise':   # A3: code checks a valid [Sn] tag is present (not that the line matches the source)
        cited=set(re.findall(r'\[(S\d+)\]',ans))&brief_ids(t); rec['cited']=sorted(cited)
        if not cited:
            if c.get('risk')=='HIGH':
                rec['outcome']='withheld'; calllog(**rec)
                return out+f"\nChamber {slot} answer withheld: it cited none of its sources."
            note="UNSOURCED\n"
    if kind_of(t)=='advise':   # any token outside the brief's commands: list replaces the whole answer
        bad=cmd_violations(ans,t,msg); rec['cmd_viol_n']=len(bad)
        if bad:
            rec['outcome']='replaced'; calllog(**rec); state['last_ch']={'slot':slot,'t':time.time()}
            return out+("\n\n" if out else "")+f"Chamber {slot} says:\n"+replacement(slot,ans,t,bad)+("\n"+caution_of(c) if caution_of(c) else '')
    rec['outcome']='shown'; calllog(**rec); state['last_ch']={'slot':slot,'t':time.time()}
    ch['ex'].append((msg,ans)); ch['ex']=ch['ex'][-2:]
    tail="\n"+caution_of(c) if caution_of(c) else ''   # A8: appended after generation, outside the model's control
    return out+("\n\n" if out else "")+f"Chamber {slot} says:\n"+note+ans+tail

# ===================== v0.10 option (a): command allow-list  =====================
TOOLS={'git','wrangler','npm','pnpm','yarn','curl','gh','pip','brew','bunx','node'}
EXTRACT_SLOTS={'04','05','06'}   # v0.14 fallback only: a registry entry without answer_kind
def is_advise(c): return c.get('answer_kind', 'advise' if c['slot'] in EXTRACT_SLOTS else 'create')=='advise'   # v0.15: advise chambers print brief lines verbatim
def caution_of(c): return c['caution'] if 'caution' in c else (CAUTION if c['slot']=='06' and 'answer_kind' not in c else '')
def allow_list(t):
    fm=t.split('\n---',1)[0]; m=re.search(r'^commands:\n((?:  - .*\n?)+)',fm,re.M)
    return [re.match(r'\s+- "(.+): (S\d+)"',l).group(1) for l in m.group(1).splitlines() if re.match(r'\s+- "(.+): (S\d+)"',l)] if m else []
def src_urls(t):
    fm=t.split('\n---',1)[0]; return dict(re.findall(r'^\s+(S\d+): (\S+)',fm,re.M))
def _cmd_tokens(line):
    w=line.strip().lstrip('$ ').split()
    if w[:1]==['npx']: w=w[1:]
    if not w or w[0] not in TOOLS: return []
    words=[]; flags=[]
    for x in w[1:]:
        if x.startswith('#'): break
        if x in ('&&','|','||',';'): break
        if x.startswith('-'): flags.append(x.split('=')[0])
        elif not flags and re.fullmatch(r'[a-z][a-z-]*',x) and len(words)<3: words.append(x)
    return [('cmd',w[0],words,flags)]
def answer_tokens(ans):
    out=[]; segs=[]
    for m in re.finditer(r'```[^\n]*\n(.*?)```',ans,re.S): segs.append(('block',m.group(1)))
    rest=re.sub(r'```.*?```','',ans,flags=re.S)
    for m in re.finditer(r'`([^`\n]+)`',rest): segs.append(('inline',m.group(1)))
    for kind,seg in segs:
        for line in seg.splitlines():
            if re.match(r'\s*#',line): continue
            ct=_cmd_tokens(line)
            if ct: out+=ct; continue
            m=re.match(r'\s*\[\[?\s*([A-Za-z_][\w.-]*)\s*\]\]?\s*$',line)
            if m: out.append(('key',m.group(1))); continue
            m=re.match(r'\s*"?([A-Za-z_][\w.-]*)"?\s*[=:]',line) if kind=='block' else re.fullmatch(r'\s*([a-z]+(?:_[a-z]+)+)\s*',line)
            if m and not (kind=='block' and line.strip().endswith(':') ) : out.append(('key',m.group(1)))
    return out
def cmd_violations(ans,t,msg):
    allowed=set(allow_list(t)); heads=[a for a in allowed]; low=msg.lower(); bad=[]
    for tok in answer_tokens(ans):
        if tok[0]=='key':
            k=tok[1]
            if k.isupper() or re.fullmatch(r'<.*>',k): continue      # user-chosen env names and placeholders pass
            if k in allowed or k.lower() in low: continue
            bad.append(k); continue
        _,tool,words,flags=tok; words=[x for x in words if not re.fullmatch(r'<.*>',x)]
        best=None
        for n in range(len(words),-1,-1):
            h=' '.join([tool]+words[:n])
            if h in allowed: best=(n,h); break
        full=' '.join([tool]+words+flags)   # report head + subcommand + flags
        if not best or (best[0]==0 and words):
            if ' '.join([tool]+words[:1]).lower() not in low: bad.append(full)
            continue
        n,h=best
        for f in flags:
            prefixes=[' '.join([tool]+words[:k]) for k in range(n,-1,-1)]
            if not any(f"{p} {f}" in allowed for p in prefixes) and f"{h} {f}".lower() not in low and f not in ('--',): bad.append(full)
    seen=[]; [seen.append(b) for b in bad if b not in seen]
    return seen
def replacement(slot,ans,t,bad):
    urls=src_urls(t); cited=[s for s in sorted(set(re.findall(r'\[(S\d+)\]',ans))) if s in urls] or sorted(urls)
    return f"Chamber {slot} doesn't have verified steps for this. It would need: "+", ".join(bad)+". Source to check: "+"; ".join(f"[{s}] {urls[s]}" for s in cited)

def facts_of(t): 
    m=re.search(r'## Current facts[^\n]*\n((?:- .*\n)+)',t); return [l[2:].strip() for l in m.group(1).splitlines()] if m else []
def chamber_extract(port,c,msg,state,out,now):
    """A-3: model picks brief fact lines by number; host prints them verbatim. Invention zero by construction (no frame, v0.12)."""
    slot=c['slot']; t,why=brief(c)
    if why: return out+f"\n{why}"
    if stale(c,now): return out+f"\nChamber {slot} does not answer while stale."
    F=facts_of(t); num="\n".join(f"{i+1}. {x}" for i,x in enumerate(F))
    sysm=HOUSE+"\n\n"+t+"\n\nnow_utc: "+now.strftime('%Y-%m-%dT%H:%M:%SZ')+"\n\nEXTRACT MODE. Numbered facts:\n"+num+"\n\nReply in exactly one line and nothing else:\nLINES: <comma-separated numbers of the facts that answer the user, most important first, or NONE>"
    t0=time.time(); rec={'slot':slot,'mode':'extract'}
    try:
        d=post(port,'/v1/chat/completions',{"messages":[{"role":"system","content":sysm},{"role":"user","content":msg}],
            "temperature":0,"max_tokens":CAP_TOKENS,"chat_template_kwargs":{"reasoning_effort":"low"}},timeout=CAP_SECS)
        ans=(d['choices'][0]['message'].get('content') or '').strip(); u=d.get('usage',{}); rec.update(completion_tokens=u.get('completion_tokens'),prompt_tokens=u.get('prompt_tokens'))
    except Exception as e:
        rec.update(outcome='unavailable',err=type(e).__name__); calllog(**rec); return out+f"\nChamber {slot} is unavailable right now."
    rec['secs']=round(time.time()-t0,2)
    m=re.search(r'LINES:\s*([0-9,\s]+|NONE)',ans,re.I)
    picks=[int(x) for x in re.findall(r'\d+',m.group(1))] if m else []
    picks=[p for i,p in enumerate(picks) if 1<=p<=len(F) and p not in picks[:i]]
    rec['picks']=picks
    if not picks:
        rec['outcome']='no_lines'; calllog(**rec)
        urls=src_urls(t); return out+("\n\n" if out else "")+f"Chamber {slot} says:\nChamber {slot} has no verified guidance for this. Sources to check: "+"; ".join(f"[{s}] {u}" for s,u in sorted(urls.items()))+("\n"+caution_of(c) if caution_of(c) else '')
    rec['outcome']='shown'; calllog(**rec); state['last_ch']={'slot':slot,'t':time.time()}
    return out+("\n\n" if out else "")+f"Chamber {slot}, from its sourced brief:\n"+"\n".join(f"{i+1}. {F[p-1]}" for i,p in enumerate(picks))+("\n"+caution_of(c) if caution_of(c) else '')
YES=re.compile(r"^\s*(yes|y|yes please|yes, run it|do it)\W*\s*$",re.I)
def turn(port,msg,state):
    h=state.pop('held',None)
    if h and YES.match(msg):
        now=datetime.datetime.now(datetime.timezone.utc); hm=now.strftime('%H:%M')
        if time.time()-h['t']>HOLD_SECS:
            out="That hold expired after 10 minutes. Nothing ran."
        else:
            if h['slot'] is None:   # v0.13 G-5: NONE hold -> top-1 chamber at any score, or stop under floor
                q=emb(["task: search result | query: "+h['msg']])[0]
                s1,c1=max([(cos(q,e),c) for e,c in zip(CE,REG)],key=lambda x:x[0])
                if s1<CFG['floor']:
                    out="No chamber connected for this."
                    state.setdefault('hist',[]).extend([{"role":"user","content":msg},{"role":"assistant","content":out}])
                    return {"kind":"HELD_YES","out":out,"voice_secs":0}
                h=dict(h,slot=c1['slot'])
            c=next(x for x in REG if x['slot']==h['slot'])
            line=f"Chamber {c['slot']}: {c['title']} | "+(f"STALE since {c['fresh_until']}" if stale(c,now) else f"fresh to {c['fresh_until']}")+f" | checked {hm} UTC"
            out=chamber_turn(port,c,h['msg'],state,line+"\nYes received for the held request. Chambers only write text; nothing else runs.",now)   # A2: only the held action
        state.setdefault('hist',[]).extend([{"role":"user","content":msg},{"role":"assistant","content":out}])
        return {"kind":"HELD_YES","out":out,"voice_secs":0}
    r=_turn07(port,msg,state)
    lc=state.get('last_ch')
    if r.get('kind')=='NONE' and lc and time.time()-lc['t']<=FOLLOW_SECS and not state.get('held') and r['out'].startswith('No chamber connected'):
        c=next(x for x in REG if x['slot']==lc['slot']); now=datetime.datetime.now(datetime.timezone.utc); hm=now.strftime('%H:%M')
        line=f"Chamber {c['slot']} (follow-up): {c['title']} | "+(f"STALE since {c['fresh_until']}" if stale(c,now) else f"fresh to {c['fresh_until']}")+f" | checked {hm} UTC"
        out=chamber_turn(port,c,msg,state,line,now)
        if state.get('hist'): state['hist'][-1]={"role":"assistant","content":out}
        return {"kind":"FOLLOWUP","out":out,"voice_secs":r.get('voice_secs',0)}
    return r
