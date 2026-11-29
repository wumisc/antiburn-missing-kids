#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公益找孩子数据管线：宝贝回家寻子网 → 规范化 JSON。

用法：
    python3 tools/fetch_missing_kids.py [--out kids.json] [--assets <assets目录>] [--limit 12]

规则：
  * 只取「家寻宝贝」栏目（家庭找孩子），排除「送养」类（多为成年人寻亲，不符合板块定位）。
  * 按注册日期倒序 = 最新发布优先；同日期按编号倒序。
  * 抓取失败 / 合格条目不足 3 条时**不覆盖**旧文件，保证接口永远有数据。
  * 照片用官网缩略图地址（s_ 前缀），详情页与列表页同一张。

数据仅供公益传播线索；发现线索请拨 110 或联系宝贝回家官方。
"""
import argparse
import datetime
import json
import os
import re
import sys
import urllib.request

HOME = "https://baobeihuijia.com/bbhj/"
# 上游明确标注禁止转发/转载的条目一律不上架
BAN_RE = re.compile(r"禁止(转发|转载|复制)")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) antiburn-welfare/1.0"}
CONTACT = {
    "tel": "0435-3338090",
    "mobile": "13039194000",
    "email": "baobeihuijia@yeah.net",
    "qq_group": "1840533",
    "service_time": "08:00-11:30 13:00-16:30 17:00-23:00",
    "address": "吉林省通化市东昌区新华大街135号",
}


def get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def text_of(html):
    t = re.sub(r"<script[\s\S]*?</script>", "", html)
    t = re.sub(r"<style[\s\S]*?</style>", "", t)
    t = re.sub(r"<[^>]+>", "\n", t)
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"[ \t　]+", " ", t)


KEYS = ("寻亲类别", "失踪类型", "寻亲编号", "姓名", "性别", "出生日期",
        "失踪时身高", "失踪时间", "失踪地点", "失踪者特征描述", "其他资料",
        "注册时间", "跟进志愿者")


def field(t, key):
    # 值可能与键同行，也可能在下一行；空值时不允许吞下一个键
    m = re.search(re.escape(key) + r"[：:]\s*([^\n]*)", t)
    v = m.group(1).strip() if m else ""
    if v.endswith("：") or v.endswith(":") or v in KEYS:
        return ""
    return v


def parse_list(html, pane_id="homefind"):
    """首页栏目面板：每个 person-image 块 = 照片 + 详情链接 + [编号]姓名 + 注册日期。

    v3.4.2：pane_id 可指定 homefind（家寻宝贝）或 findhome（宝贝寻家），两块结构一致。
    """
    pane = html.split('id="%s"' % pane_id, 1)
    if len(pane) < 2:
        return []
    pane = pane[1].split('id="', 1)[0]
    out = []
    for blk in pane.split('person-image col')[1:]:
        href = re.search(r'href="(/bbhj/contents/\d+/\d+\.html)"', blk)
        img = re.search(r'<img[^>]*src="([^"]+)"', blk)
        who = re.search(r">\[(\d+)\]([^<]*)</a>", blk)
        reg = re.search(r"注册日期：(\d{4}-\d{2}-\d{2})", blk)
        if not (href and who and reg):
            continue
        out.append({
            "id": int(who.group(1)),
            "name": who.group(2).strip(),
            "reg_date": reg.group(1),
            "url": "https://baobeihuijia.com" + href.group(1),
            "photo": ("https://baobeihuijia.com" + img.group(1)) if img else "",
        })
    return out


def parse_channel(html, ch="4"):
    """栏目列表页（如 /bbhj/channels/4.html = 宝贝寻家）：每条 = 照片 + [编号]姓名 + 详情链接。

    v3.4.2：首页「宝贝寻家」面板里的条目普遍标注禁止转发，改为从栏目列表页取，
    逐条按 BAN_RE 过滤；注册时间从详情页补。
    """
    out = []
    for m in re.finditer(r'href="(/bbhj/contents/%s/(\d+)\.html)"[^>]*>\s*(?:<img[^>]*src="([^"]+)")?[^<]*',
                         html):
        pass
    # 用块切分更稳：每个 <li> / 卡片块里同时出现照片、链接与 [编号]姓名
    for blk in re.split(r'(?=<a[^>]+href="/bbhj/contents/%s/)' % ch, html)[1:]:
        href = re.search(r'href="(/bbhj/contents/%s/(\d+)\.html)"' % ch, blk)
        img = re.search(r'<img[^>]*src="([^"]+)"', blk)
        who = re.search(r">\[(\d+)\]([^<]*)</a>", blk)
        reg = re.search(r"注册日期：(\d{4}-\d{2}-\d{2})", blk)
        if not (href and who):
            continue
        src = img.group(1) if img else ""
        # 无照片时站点给的是占位图，当作没有，别把占位图当线索照片展示
        if "none-240-300" in src:
            src = ""
        out.append({
            "id": int(who.group(1)),
            "name": who.group(2).strip(),
            "reg_date": reg.group(1) if reg else "",
            "url": "https://baobeihuijia.com" + href.group(1),
            "photo": ("https://baobeihuijia.com" + src) if src.startswith("/") else src,
        })
    return out


def parse_detail(html, base):
    t = text_of(html)
    d = dict(base)
    d["type"] = field(t, "失踪类型")
    d["category"] = field(t, "寻亲类别")
    d["gender"] = field(t, "性别")
    d["birth"] = field(t, "出生日期")
    d["height"] = field(t, "失踪时身高")
    d["lost_time"] = field(t, "失踪时间")
    d["lost_place"] = field(t, "失踪地点")
    d["feature"] = field(t, "失踪者特征描述")
    # v3.4.2：栏目列表页不带日期，从详情页补注册时间（值在下一行）
    reg = field(t, "注册时间")
    m = re.search(r"\d{4}-\d{2}-\d{2}", reg)
    d["reg_date"] = m.group(0) if m else ""
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="kids.json")
    ap.add_argument("--assets", default="")
    ap.add_argument("--limit", type=int, default=12)
    a = ap.parse_args()

    home_html = get(HOME)
    entries = parse_list(home_html, "homefind")
    # 寻家用栏目列表页（首页面板的条目普遍禁止转发，已实测 8/8）
    find_entries = parse_channel(get(HOME + "channels/4.html"))
    entries.sort(key=lambda e: (e["reg_date"], e["id"]), reverse=True)
    find_entries.sort(key=lambda e: (e["reg_date"], e["id"]), reverse=True)
    seen, items = set(), []
    for e in entries:
        if len(items) >= a.limit:
            break
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        try:
            d = parse_detail(get(e["url"]), e)
        except Exception as ex:
            print("skip detail", e["id"], ex, file=sys.stderr)
            continue
        if d.get("category") and d["category"] != "家寻宝贝":
            continue
        if not d.get("type") or d["type"] == "送养":
            continue
        if not d.get("lost_place") and not d.get("feature"):
            continue
        # 上游个别登记明确标注「禁止转发 / 禁止转载」：公益传播也不能越过这条，
        # 直接跳过，宁可少一条。
        if BAN_RE.search(d.get("feature", "") or ""):
            continue
        items.append(d)

    if len(items) < 3:
        print("合格条目不足 3 条（%d），保留旧数据不覆盖" % len(items), file=sys.stderr)
        return 1

    # v3.4.2：宝贝寻家（孩子在找家）。判定放宽：不看失踪类型（多为送养/被拐），
    # 只要求有姓名 + 有效详情链接，条数不足 3 条就整段不输出，App 侧卡片自隐。
    find_items = []
    seen_f = set()
    for e in find_entries:
        if len(find_items) >= a.limit:
            break
        if e["id"] in seen_f:
            continue
        seen_f.add(e["id"])
        try:
            d = parse_detail(get(e["url"]), e)
        except Exception as ex:
            print("skip find detail", e["id"], ex, file=sys.stderr)
            continue
        d["category"] = "宝贝寻家"
        if d.get("type") == "送养" and not d.get("lost_place"):
            pass
        if not d.get("name") or d["name"] in ("未知", "无名", "不详"):
            continue
        if BAN_RE.search(d.get("feature", "") or ""):
            continue
        find_items.append(d)
    if len(find_items) < 3:
        print("寻家条目不足 3 条（%d），本段不输出" % len(find_items), file=sys.stderr)
        find_items = []
    find_items.sort(key=lambda e: (e.get("reg_date") or "", e["id"]), reverse=True)
    for d in items:
        d.setdefault("category", "家寻宝贝")

    doc = {
        "schema": 1,
        # 独立接口标识：任何 APK 都可以拿这份 JSON + layout.json 直接接公益板块
        "api": "antiburn-kids/v1",
        "layout": "layout.json",
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "宝贝回家寻子网 baobeihuijia.com · 家寻宝贝",
        "source_url": HOME,
        "notice": "信息来自宝贝回家志愿者协会登记，仅供公益传播线索；发现线索请拨 110 或联系官方。",
        "contact": CONTACT,
        "items": items,
        "items_findhome": find_items,
    }
    blob = json.dumps(doc, ensure_ascii=False, indent=1)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(blob + "\n")
    if a.assets:
        os.makedirs(a.assets, exist_ok=True)
        with open(os.path.join(a.assets, "kids.json"), "w", encoding="utf-8") as f:
            f.write(blob + "\n")
    print("ok %d items + %d find-home -> %s" % (len(items), len(find_items), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
