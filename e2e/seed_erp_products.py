"""Test data for erp_products_check.py: a few items, prices and stock, and an empty Canvas website.

Only for a test site with ERPNext: it removes the site's Studio website and its products.
Run from the bench's sites folder: ../env/bin/python ../apps/abenext_studio/e2e/seed_erp_products.py <site>
"""
import io
import sys

import frappe

frappe.init(site=sys.argv[1], sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
frappe.flags.mute_emails=True
from abenext_studio.tests.test_templates import drop_website
from abenext_studio.tests.test_start import clear
from abenext_studio.engine import packages, erp_products as erp
clear(); drop_website(); erp.forget()
w=packages.create_website("canvas")["website"]
frappe.db.sql("delete from `tabStudio Product`")
frappe.db.set_value("Studio Website",w,{"public_routing":"Studio pages and home page","website_name":"Oasis Print House","company_name":"Oasis Print House"})
[frappe.db.set_single_value(erp.SETTINGS,k,v) for k,v in {"enabled":0,"price_list":None,"warehouse":None,"show_price":1,"show_stock":1,"show_unit":0}.items()]; frappe.clear_document_cache(erp.SETTINGS,erp.SETTINGS)
frappe.db.delete("Item Price",{"price_list":["like","Studio %"]}); frappe.db.delete("Bin",{"item_code":["like","OPH-%"]})
co=frappe.get_all("Company",pluck="name")[0]; ab=frappe.db.get_value("Company",co,"abbr")
if not frappe.db.exists("Price List","Website Prices"): frappe.get_doc({"doctype":"Price List","price_list_name":"Website Prices","currency":"AED","selling":1,"enabled":1}).insert()
def item(code,name,group,desc,**k):
    if frappe.db.exists("Item",code): return
    frappe.get_doc({"doctype":"Item","item_code":code,"item_name":name,"item_group":group,"stock_uom":"Nos","is_stock_item":1,"description":desc,**k}).insert()
from PIL import Image,ImageDraw
def pic(name,bg,fg,shape):
    im=Image.new("RGB",(900,700),bg); d=ImageDraw.Draw(im)
    if shape=="mug": d.rounded_rectangle((280,200,580,540),30,fill=fg); d.arc((540,270,700,460),-90,90,fill=fg,width=34)
    if shape=="shirt": d.polygon([(300,170),(400,140),(500,140),(600,170),(700,290),(620,340),(585,300),(585,570),(315,570),(315,300),(280,340),(200,290)],fill=fg)
    if shape=="bag": d.rounded_rectangle((290,270,610,590),16,fill=fg); d.arc((350,150,550,400),180,360,fill=fg,width=24)
    b=io.BytesIO(); im.save(b,"PNG")
    f=frappe.db.get_value("File",{"file_name":name},"file_url")
    return f or frappe.get_doc({"doctype":"File","file_name":name,"content":b.getvalue(),"is_private":0}).insert().file_url
item("OPH-MUG","Ceramic mug","Products","A white ceramic mug with your design, printed on both sides. It holds 330 ml.",image=pic("oph-ceramic.png","#f3b72e","#ffffff","mug"))
item("OPH-BAG","Cotton bag","Products","A strong cotton bag with long handles. Good for shops and events.",image=pic("bag.png","#1f7a5c","#f4ead6","bag"))
item("OPH-DESIGN","Design service","Services","We prepare your artwork for printing.",is_stock_item=0)
if not frappe.db.exists("Item","OPH-SHIRT"):
    item("OPH-SHIRT","Classic T-shirt","Products","A soft cotton T-shirt, printed with your design.",has_variants=1,attributes=[{"attribute":"Colour"}],image=pic("shirt.png","#3465c9","#ffffff","shirt"))
    from erpnext.controllers.item_variant import create_variant
    for c in ("White","Black"):
        v=create_variant("OPH-SHIRT",{"Colour":c}); v.insert(); print(v.name)
for v in frappe.get_all("Item",{"variant_of":"OPH-SHIRT"},["name"]): 
    if not frappe.db.exists("Item Price",{"item_code":v.name,"price_list":"Website Prices"}): frappe.get_doc({"doctype":"Item Price","item_code":v.name,"price_list":"Website Prices","price_list_rate":45 if v.name.endswith("WHI") else 49}).insert()
for c,r in (("OPH-MUG",25),("OPH-BAG",18),("OPH-DESIGN",120)):
    frappe.db.delete("Item Price",{"item_code":c}); frappe.get_doc({"doctype":"Item Price","item_code":c,"price_list":"Website Prices","price_list_rate":r}).insert()
frappe.db.commit()
v=[x.name for x in frappe.get_all("Item",{"variant_of":"OPH-SHIRT"},["name"])]
se=frappe.get_doc({"doctype":"Stock Entry","stock_entry_type":"Material Receipt","company":co,"items":[{"item_code":c,"qty":5,"t_warehouse":f"Stores - {ab}","basic_rate":7} for c in ("OPH-MUG",*v)]}); se.insert(); se.submit()
# ERPNext rights for the test people, as an ERPNext administrator would give them
for u in ("sana.admin@studio.test","ayesha.content@studio.test"):
    if frappe.db.exists("User",u): frappe.get_doc("User",u).add_roles("Sales User","Stock User")
frappe.db.commit(); print("ready",co, frappe.db.get_value("Bin",{"item_code":"OPH-MUG"},"actual_qty")); frappe.destroy()
