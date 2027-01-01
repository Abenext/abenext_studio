"""Writes template packages from compact descriptions (R110).

Each batch_N.py holds the texts and section choices of five templates. The palette, fonts and corner radius come from the
approved design references: branch design/website-theme-batch-50, folder docs/design/theme-batch. Check that folder out and
give its path in THEME_SOURCE. Running a batch again overwrites its packages, including changes made by hand.

Usage: THEME_SOURCE=<path>/docs/design/theme-batch python3 scripts/template_packages/batch_2.py
"""

import json
import os
import pathlib
import re

ROOT=pathlib.Path(__file__).resolve().parents[2]/"abenext_studio"/"packages"
SRC=pathlib.Path(os.environ.get("THEME_SOURCE","docs/design/theme-batch"))
def P(k): return {"type":"page","page":"@"+k}
def cta(l,k): return {"label":l,"target":P(k)}
def M(f): return {"asset":f"media:{f}.webp"}
def S(key,comp,variant,props,style=None,anchor=None):
    s={"key":key,"component":comp,"variant":variant}
    if anchor: s["anchor"]=anchor
    s["props"]=props
    if style: s["style"]=style
    return s
def I(icon,title,text): return {"icon":icon,"title":title,"text":text}
def Q(*a): return [{"question":q,"answer":x} for q,x in a]
def crumbs(t): return [{"label":"Home","target":P("home")},{"label":t}]
SER="Georgia, 'Times New Roman', serif"; SAN="system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
SERIF={"Playfair Display","Lora","Fraunces","Source Serif 4"}
def page(key,title,route,desc,sections,**kw):
    return {"key":key,"title":title,"route":route,"status":"Included",**kw,"seo_description":desc,"sections":sections}
def write(pid,src,meta,website,menus,pages,content,media,colors=None,extra_theme=None):
    d=json.load(open(SRC/src/'theme.json')); t=d['theme']; f=ROOT/pid
    (f/'pages').mkdir(parents=True,exist_ok=True)
    fam=lambda n: f"'{n}', "+(SER if n in SERIF else SAN)
    col={k:v.lower() for k,v in t['colors'].items()}; col.update(colors or {})
    theme={"theme_name":meta['name'],"colors":col,"shape":t['shape'],"type":{"families":{k:fam(v) for k,v in t['type']['families'].items()},"scale":meta.get('scale') or t['type']['scale']}}
    if extra_theme: theme.update(extra_theme)
    if sum(int(col["surface"][i:i+2],16) for i in (1,3,5))<300:  # dark pages: notes, ticks and form errors in light colours
        theme["colors"]={"success":"#86dba6","success-tint":"#17362a","warning":"#f2cb7f","warning-tint":"#3b2d12","error":"#ffa79e","error-tint":"#431d1b","info":"#a3c8f5","info-tint":"#1b2f47",**col}
    comps={}
    vers={p.parent.name:json.load(open(p))['version'] for p in (ROOT.parent/'components').glob('*/component.json')}
    for p in pages:
        for s in p['sections']: comps[s['component']]='^'+'.'.join(vers[s['component']].split('.')[:2])+'.0'
    m={"format":"abenext-studio-template","format_version":1,"id":pid,"name":meta['name'],"version":"1.0.0","summary":meta['summary'],
     "author":{"name":"Abenext","url":"https://abenext.com"},"licence":{"type":"commercial","tier":"premium","file":"LICENCE.md"},
     "categories":meta['categories'],"motion_level":"low","status":"production","engine":">=1.0.0 <2.0.0",
     "requires":{"components":comps,"presets":meta['presets'],"content_types":list(content)},"pages":[p['key'] for p in pages],
     "sample":{"short_name":website['website_name'],"description":meta['blurb']},"parts":meta['parts']}
    def w(p,o): p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(o,indent=1,ensure_ascii=False)+"\n")
    w(f/'manifest.json',m); w(f/'theme.json',theme); w(f/'website.json',website); w(f/'menus.json',menus)
    for p in pages: w(f/'pages'/f"{p['key']}.json",p)
    for k,v in content.items(): w(f/'content'/f'{k}.json',v)
    w(f/'media.json',{k+'.webp':{"alt":a,"title":a} for k,a in media.items()})
    (f/'LICENCE.md').write_text(f"# {meta['name']} template licence\n\nCommercial template by Abenext. Sample text and names are fictional and may be replaced freely. The pictures are original drawings by Abenext made for this template.\n")
def records(rows):
    return [{"title":t,"slug":re.sub('[^a-z0-9]+','-',t.lower()).strip('-'),"studio_status":"Approved","sort_order":i+1,"values":v} for i,(t,v) in enumerate(rows)]
def menu(head,foot): 
    L=lambda x:{"label":x[0],"page":"@"+x[1],**({"anchor":x[2]} if len(x)>2 else {})}
    return {"Header":[L(x) for x in head],"Footer":[{"label":g,"children":[L(x) for x in xs]} for g,xs in foot]}


# ---------------------------------------------------------------- compact descriptions (from batch 2)
PARTS={"steps":("How it works","The steps, one after another"),"rows":("Pictures with text","Large pictures with a few words beside each"),"split":("Why you","Short reasons beside a heading"),"faq":("Questions","Common questions and answers"),"values":("Short promises","Three short points in a row"),"ticker":("Moving words","A line of words between two sections"),"gallery":("Gallery","Pictures of your work"),"closeup":("Up close","One picture with its details explained"),"table":("Comparison table","A table that compares what you offer"),"pairs":("What changes","Everyday problems beside what you do about them"),"panels":("Two ways","Two panels for two kinds of visitor"),"services":("Services","One main service and the others beside it"),"text":("Introduction","A short text about you"),"features":("Highlights","A few highlights with icons"),"checklist":("Steps and checklist","Steps beside a list of things to prepare")}


class Site:
    """One template. `things` is (menu label, page key, route, name of one record); `kind` is product or service."""

    def __init__(self,pid,src,name,biz,does,tag,mail,no,addr,cta,things,second,kind="service",cats=(),summary="",header="split",net="Instagram",scale=None,colors=None,footer="tinted",all=None):
        self.__dict__.update(locals()); self.all_=self.__dict__.pop("all"); self.presets={"reveal":"^1.0.0"}; self.type=f"studio.{kind}"; self.parts=[]
        self.blurb=f"{biz} {does}. This is sample content: replace it with your own."
        h={"brand_text":biz,"cta":{"label":cta,"target":P("contact")}}
        self.head={"split":S("header","site.header","split",h,{"sticky":True,"border":True}),"centered":S("header","site.header","centered",h,{"sticky":True,"border":True}),"mega":S("header","nav.header-mega","split",h,{"sticky":True}),"right":S("header","nav.header-mega","right",h,{"sticky":True})}[header]
        self.foot=S("footer","nav.footer-columns",footer,{"blurb":self.blurb})
    def go(self,label=None,key="contact"): return cta(label or self.cta,key)
    def all(self): return cta(self.__dict__.get("all_") or f"See all {self.things[0].lower()}",self.things[1])
    # heroes
    def hero(self,kind,variant,eyebrow,heading,lead,pics,accent=None,style=None,points=None,label=None,second=None):
        p={"eyebrow":eyebrow,"heading":heading,"lead":lead,"primary_cta":self.go(),"secondary_cta":cta(second or self.things[0],self.things[1])}
        if accent and kind=="collage": p["accent"]=accent
        elif accent: p["heading"]=f"{heading} {accent}"
        if points: p["points"]=points
        if kind=="collage": p["pictures"]=[{"image":M(x)} for x in pics]
        else: p["image"]=M(pics[0])
        if label and kind=="blueprint": p["image_label"]=label
        return S("hero",f"hero.{kind}",variant,p,style)
    def top(self,title,lead,pic=None,points=None,card=None,button=True):
        p={"breadcrumbs":crumbs(title if len(title)<40 else self.second[0]),"heading":title,"lead":lead}
        if button: p["primary_cta"]=self.go()
        if pic: p["image"]=M(pic)
        if card: p["card"]={"icon":card[0],"title":card[1],"points":card[2]}
        return S("intro","hero.page","photo" if pic else "card" if card else "plain",p)
    # lists of records
    def list(self,variant,heading=None,eyebrow=None,lead=None,limit=6,link="Read more",style=None,key="list",more=True,filter=False,all="Everything"):
        comp="products" if self.kind=="product" else "cards"
        p={"collection":self.type,"limit":limit}
        if heading: p["heading"]=heading
        if eyebrow: p["eyebrow"]=eyebrow
        if lead: p["lead"]=lead
        if variant!="photo": p["link_label"]=link
        if comp=="products": p.update(show_filter=filter,all_label=all)
        if more and heading: p["more"]=self.all()
        return S(key,f"collection.{comp}",variant,p,style,key if heading else None)
    # the rest
    def steps(self,heading,items,eyebrow=None,variant="horizontal",style=None,checklist=None,key="steps"):
        p={"heading":heading,"steps":[I(*i) for i in items]}
        if eyebrow: p["eyebrow"]=eyebrow
        if checklist: variant="beside-checklist"; p["checklist_heading"],p["checklist"]=checklist
        return S(key,"timeline.progress",variant,p,style,key)
    def rows(self,heading,items,eyebrow=None,variant="alternate",style=None,key="rows"):
        p={"rows":[{"image":M(a),"title":b,"text":c} for a,b,c in items]}
        if heading: p["heading"]=heading
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"content.picture-rows",variant,p,style,key)
    def split(self,heading,items,eyebrow=None,lead=None,style=None,button=None,key="split",variant="split"):
        p={"heading":heading,"items":[I(*i) for i in items]}
        if eyebrow: p["eyebrow"]=eyebrow
        if lead: p["lead"]=lead
        if button: p["cta"]=self.go(button)
        return S(key,"content.split-list",variant,p,style,key)
    def faq(self,heading,qs,eyebrow=None,variant="split",style=None,key="faq"):
        p={"heading":heading,"questions":Q(*qs)}
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"content.faq",variant,p,style,key)
    def values(self,items,variant="icons",surface="alt",key="values"): return S(key,"content.value-strip",variant,{"points":[I(*i) for i in items]},{"surface":surface})
    def ticker(self,words,icon,variant="band",key="ticker"): self.presets["marquee"]="^1.0.0"; return S(key,"content.ticker",variant,{"words":words,"icon":icon})
    def gallery(self,heading,pics,variant="mosaic",lead=None,eyebrow=None,style=None,key="gallery"):
        p={"heading":heading,"pictures":[{"image":M(x)} for x in pics]}
        if lead: p["lead"]=lead
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"media.gallery",variant,p,style,key)
    def closeup(self,heading,pic,points,eyebrow="Up close",variant="picture-left",style=None,lead=None,key="closeup"):
        p={"eyebrow":eyebrow,"heading":heading,"image":M(pic),"points":[{"title":a,"text":b,"x":x,"y":y} for a,b,x,y in points]}
        if lead: p["lead"]=lead
        return S(key,"showcase.close-up",variant,p,style,key)
    def table(self,heading,cols,rows,eyebrow=None,note="Sample values. Replace them with your own.",variant="table",style=None,key="table"):
        p={"heading":heading,"name_label":cols[0],"column_1":cols[1],"column_2":cols[2],"column_3":cols[3],"rows":[{"icon":r[0],"name":r[1],"text":r[2],"value_1":r[3],"value_2":r[4],"value_3":r[5]} for r in rows],"note":note}
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"content.capabilities",variant,p,{"values":"text",**(style or {})},key)
    def pairs(self,heading,items,eyebrow=None,style=None,variant="grid",key="pairs"):
        p={"heading":heading,"pairs":[{"problem":a,"outcome":b} for a,b in items]}
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"content.problem-outcome",variant,p,style,key)
    def panels(self,heading,a,b,variant="light-dark",style=None,key="panels"):
        return S(key,"content.two-panels",variant,{"heading":heading,"panels":[{"eyebrow":x[0],"heading":x[1],"text":x[2],"cta":cta(x[3],x[4])} for x in (a,b)]},style,key)
    def services(self,heading,hl,variant="highlight-left",eyebrow=None,nodes=None,limit=4,offset=1,style=None,key="services"):
        h={"icon":hl[0],"badge":hl[1],"title":hl[2],"text":hl[3],"points":hl[4],"link":self.all()}
        if nodes: h["hub"],h["nodes"]=nodes; self.presets["path-draw"]="^1.0.0"
        p={"heading":heading,"highlight":h,"source":"collection","collection":self.type,"limit":limit,"offset":offset,"link_label":"Read more"}
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"features.service-grid",variant,p,style or {"columns":"2" if variant=="highlight-left" else "3"},key)
    def text(self,heading,paras,eyebrow=None,variant="side-heading",style=None,key="text"):
        p={"body":"".join(f"<p>{x}</p>" for x in paras)}
        if heading: p["heading"]=heading
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"content.rich-text",variant,p,style)
    def features(self,heading,items,variant="cards",cols="3",eyebrow=None,style=None,key="features"):
        p={"heading":heading,"items":[I(*i) for i in items]}
        if eyebrow: p["eyebrow"]=eyebrow
        return S(key,"features.grid",variant,p,{"columns":cols,**(style or {})},key)
    def band(self,heading,text,surface="brand",variant="split",button=None,inset=False,plain=False):
        p={"heading":heading,"text":text,"primary_cta":self.go(button)}
        if not plain: p["secondary_cta"]=cta(self.things[0],self.things[1])
        self.cta_band=S("cta","cta.band",variant,p,{"surface":surface,**({"inset":True} if inset else {})}); return self.cta_band
    def form(self,heading,lead,interests,questions=(),eyebrow=None,message=None,company=False,thanks=None,files=None,variant="split"):
        p={"heading":heading,"lead":lead,"interests":[{"label":x} for x in interests],"button_label":self.cta if len(self.cta)<=40 else "Send","show_company":company,"show_phone":True}
        if eyebrow: p["eyebrow"]=eyebrow
        if questions: p["questions"]=[{"label":a,"kind":k,"required":False,**({"choices":c} if c else {})} for a,k,c in questions]
        if message: p["message_label"]=message
        if thanks: p["success_text"]=thanks
        if files: p["ask_files"],p["files_label"]=True,files
        return S("form","form.enquiry",variant,p)
    def detail(self,options="Good to know",others="You may also like",note=None):
        back={"back_label":f"All {self.things[0].lower()}","back":P(self.things[1])}
        if self.kind=="product":
            p={**back,"cta":self.go(),"options_heading":options,"others_heading":others,"others":3,"collection":self.type}
            if note: p["note"]=note
            return S("detail","collection.product-detail","pictures-left",p)
        return S("detail","collection.detail","split",{**back,"show_facts":False})
    def write(self,home,listing,second,form,records,media,detail=None,extra=None,contact_title="Contact"):
        """`records`: (title, summary, body, picture, icon or category, options). `second`: sections of the second page."""
        t,sec=self.things,self.second
        wrap=lambda xs:[self.head,*xs,self.foot]
        for s in home:
            if s["key"] in PARTS and s["key"] not in ("services",):
                self.parts.append({"key":s["key"],"label":PARTS[s["key"]][0],"description":PARTS[s["key"]][1],"sections":[f"home:{s['key']}"]})
        self.parts.append({"key":"second-page","label":f"{sec[0]} page","description":f"The page “{sec[0]}”","pages":[sec[1]]})
        pages=[page("home","Home","/",f"Sample website: {self.biz} {self.does}.",wrap(home)),
            page(t[1],t[0],t[2],f"{t[0]} of the sample business {self.biz}.",wrap(listing)),
            page(t[1]+"-detail",t[3],t[2]+"/{slug}",f"{t[3]} of the sample business {self.biz}.",wrap([detail or self.detail(),self.cta_band]),page_type="Collection detail",content_type=self.type),
            page(sec[1],sec[0],"/"+sec[1],f"{sec[0]} of the sample business {self.biz}.",wrap(second)),
            page("contact",contact_title,"/contact",f"Contact the sample business {self.biz}.",wrap([form]))]
        rows=[]
        for r in records:
            title,summ,body,pic,x=r[:5]; v={"summary":summ,"body":body if body.startswith("<") else f"<p>{body}</p>"}
            if pic: v["image"]=f"media:{pic}.webp"
            v["category" if self.kind=="product" else "icon"]=x
            if len(r)>5 and self.kind=="product": v["options"]=[{"label":a,"value":b} for a,b in r[5]]
            rows.append((title,v))
        anchors=[s for s in home if s.get("anchor") in ("steps","faq","gallery","rows","table")][:1]
        label={"steps":"How it works","faq":"Questions","gallery":"Gallery","rows":"A closer look","table":"At a glance"}
        def name(a):
            short=a["props"].get("eyebrow") or ""
            return short if 0<len(short)<=16 and short not in (t[0],sec[0],contact_title) else label[a["anchor"]]
        mid=[(name(a),"home",a["anchor"]) for a in anchors]
        menus=menu([(t[0],t[1]),(sec[0],sec[1]),*mid,(contact_title,"contact")],[("Explore",[(t[0],t[1]),(sec[0],sec[1])]),("Get in touch",[*mid,(contact_title,"contact")])])
        site={"website_name":self.biz,"company_name":self.biz,"tagline":self.tag,"contact_email":f"hello@{self.mail}.example","contact_phone":f"+1 555 01{self.no}","address":self.addr+", Springfield","social_links":[{"network":self.net,"url":f"https://example.com/{self.mail}/{self.net.lower()}"}]}
        meta=dict(name=self.name,summary=self.summary,categories=list(self.cats),blurb=self.blurb,presets=self.presets,parts=self.parts,scale=self.scale or {"display":[40,68],"h1":[34,54],"h2":[28,42],"h3":[21,27],"h4":[18,21],"body":[16,17]})
        write(self.pid,self.src,meta,site,menus,pages,{self.type:records_(rows),**(extra or {})},media,colors=self.colors)


records_=records
