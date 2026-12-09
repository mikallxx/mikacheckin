"""把住宿後台（Claude artifact 資料庫 `stays`）的資料寫進 index.html。

用法：python3 stays_to_posts.py stays.json
stays.json＝後台 db_list 的結果，格式為 [{"id": 文件 id, "data": {...}}, ...]

會改寫 index.html 中三段「後台產生」區塊：
  1. ALL_POSTS 裡一般住宿文章（巷往是手工版，只更新不覆蓋 render）
  2. deals 裡的折扣碼
  3. COPY_TEXTS 裡的詢問訊息、分享文案
"""
import json, re, sys, html, pathlib

ROOT = pathlib.Path(__file__).parent
SRC = ROOT / "index.html"
HANDMADE = {"hangwang": "renderHangwang"}   # 手工版文章：沿用自己的 render

def md(t):
    """後台標記 → HTML：**粗體**、[[紅字]]"""
    t = html.escape(str(t or "").strip(), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[\[(.+?)\]\]", r'<strong class="off">\1</strong>', t)
    return re.sub(r"\s*\n\s*", "<br>", t)

def plain(t):
    t = re.sub(r"\*\*|\[\[|\]\]", "", str(t or "")).strip()
    return "" if t in EMPTY_WORDS else t

EMPTY_WORDS = {"", "無", "沒有", "-", "－", "—", "N/A", "n/a", "不適用", "未確認", "x", "X"}

def ok(v):
    return v is not None and str(v).strip() not in EMPTY_WORDS

def host_of(s):
    if s.get("cat") == "露營": return "營區"
    if s.get("cat") == "飯店旅館":
        return "飯店" if re.search(r"飯店|酒店", (s.get("kind") or "") + s.get("name", "")) else "旅店"
    return "民宿"

def type_of(s):
    k = s.get("kind") or ""
    if k and "（" not in k: return k
    return {"飯店旅館": "旅店"}.get(s.get("cat"), s.get("cat") or k)

def js(v):
    return json.dumps(v, ensure_ascii=False)

PLATFORMS = {"agoda": "Agoda", "booking": "Booking.com", "trip.com": "Trip.com", "hotels.com": "Hotels.com", "expedia": "Expedia",
             "klook": "Klook", "kkday": "KKday", "asiayo": "AsiaYo", "easytravel": "易遊網", "liontravel": "雄獅旅遊",
             "airbnb": "Airbnb", "rakuten": "樂天旅遊", "jalan": "Jalan", "eztravel": "易遊網"}

def auto_label(l):
    """按鈕文字沒填：依網址判斷平台，例如「Agoda 訂房」"""
    url = (l.get("url") or "").lower()
    for k, name in PLATFORMS.items():
        if k in url: return f"{name} 訂房"
    return "官網訂房" if l.get("type") == "官網訂房" else "查看空房與價格"

def flag(s, k):
    """後台「有優惠碼／有 LINE／有訂房連結」開關；舊資料沒有開關時依內容判斷"""
    if k in s: return bool(s[k])
    if k == "useCode": return ok(s.get("code")) or ok(s.get("codeNote"))
    if k == "useLine": return ok(s.get("lineUrl"))
    return any(ok(l.get("url")) for l in s.get("links", []))

def clean(s):
    """關掉的開關 → 對應欄位當作空白"""
    s = dict(s)
    if not flag(s, "useCode"):
        for k in ("code", "codeNote", "codeCond"): s[k] = ""
    if not flag(s, "useLine"):
        for k in ("lineUrl", "lineId", "askText"): s[k] = ""
    if not flag(s, "useLinks"): s["links"] = []
    return s

def post_entry(pid, s, old_tags):
    p = {"id": pid}
    if s.get("status") != "已上線" and pid not in LIVE: p["draft"] = True
    p.update(real=True, region=s.get("region", ""), area=s.get("area", ""), cat=s.get("cat", ""), type=type_of(s))
    if s.get("kind"): p["kind"] = s["kind"]
    p["title"] = plain(s.get("title"))
    for old, new in NAME_FIX.get(pid, []): p["title"] = p["title"].replace(old, new)
    p["excerpt"] = plain(s.get("excerpt"))
    p["tags"] = old_tags or [x for x in [s.get("region"), s.get("area"), s.get("cat")] if x]
    p["textCover"] = s.get("cover") or ["#F2C230", "#C98A1A", "#4A3410"]
    p["motif"] = s.get("motif") or "mount"
    p["host"] = host_of(s)
    if s.get("photo") in ("缺照片", "等商家授權") and not (ROOT / "img" / pid / "01.jpg").exists(): p["soon"] = True
    for k in ("code", "lineUrl", "lineId", "video", "gRating", "gCount", "gDate", "mapUrl", "website", "breakfast", "priceDate", "priceLevel", "phone"):
        if ok(s.get(k)): p[k] = str(s[k]).strip()
    if pid in LINE_FIX: p["lineUrl"] = LINE_FIX[pid]
    if pid in PHONE_FIX: p["phone"] = PHONE_FIX[pid]
    if pid in GALLERY: p["gal"] = GALLERY[pid]
    if pid in ROOM_FIX: p["roomCount"] = ROOM_FIX[pid]
    for k in ("codeNote", "price", "roomsIntro", "spaces", "facilityText", "kitchen", "breakfastText", "dinner", "nearbyIntro", "priceBtn"):
        if ok(s.get(k)): p[k] = md(s[k])
    if ok(s.get("codeCond")): p["codeCond"] = md(s["codeCond"]).rstrip("。")
    for k in ("address", "capacity", "checkin"):
        if ok(s.get(k)): p[k] = html.escape(s[k].strip(), quote=False)
    pk = "，".join(x for x in [s.get("parking"), s.get("parkingNote")] if ok(x))
    if pk: p["parkingText"] = md(pk)
    bf_txt = {"可自選": "可自選（訂房時告知要不要附早餐）"}.get(s.get("breakfast"), s.get("breakfast"))
    bf = "，".join(x for x in [bf_txt, s.get("breakfastNote")] if ok(x))
    if bf: p["breakfastInfo"] = md(bf)
    if s.get("breakfastVeg"): p["breakfastVeg"] = True
    if s.get("dinnerVeg"): p["dinnerVeg"] = True
    p["intro"] = [md(t) for t in s.get("intro", []) if plain(t)]
    for k in ("indoor", "outdoor", "tentGear"):
        l = [md(t) for t in s.get(k, []) if plain(t)]
        if l: p[k] = l
    rows = [{k: md(r.get(k, "")) for k in ("floor", "type", "fit")} for r in s.get("roomRows", []) if any(plain(r.get(k)) for k in ("floor", "type", "fit"))]
    if rows: p["roomRows"] = rows
    rules = [{"cat": r.get("cat") or "其他", "text": md(r["text"])} for r in s.get("rules", []) if plain(r.get("text"))]
    if rules: p["rules"] = rules
    nb = [{k: (str(n.get(k) or "").strip()) for k in ("name", "group", "drive", "dist", "url")} for n in s.get("nearby", []) if plain(n.get("name"))]
    for n in nb: n["name"] = html.escape(n["name"], quote=False)
    for fx in NEARBY_ADD.get(pid, []):  # 補充的附近景點：同名就覆寫距離，沒有就加在後面
        hit = next((n for n in nb if n["name"] == fx["name"]), None)
        if hit: hit.update({k: v for k, v in fx.items() if v})
        else: nb.append({k: fx.get(k, "") for k in ("name", "group", "drive", "dist", "url")})
    if nb: p["nearby"] = nb
    links = [{"type": l.get("type") or "訂房平台", "label": html.escape(plain(l.get("label")) or auto_label(l), quote=False), "url": l["url"].strip()}
             for l in s.get("links", []) if ok(l.get("url"))]
    if links: p["links"] = links
    if ok(s.get("bath")): p["bath"] = s["bath"]
    if ok(s.get("bathNote")): p["bathNote"] = md(s["bathNote"])
    ann = [{"name": html.escape(plain(a.get("name")), quote=False), "items": md(a.get("items"))} for a in s.get("annexes", []) if plain(a.get("name"))]
    if ann: p["annexes"] = ann
    x = {}
    for b in range(2, 7):
        l = [{"title": html.escape(plain(e.get("title")), quote=False), "text": md(e.get("text"))} for e in s.get(f"x{b}", []) if plain(e.get("title")) or plain(e.get("text"))]
        if l: x[str(b)] = l
    if x: p["x"] = x
    if s.get("naBlocks"): p["na"] = sorted(set(int(n) for n in s["naBlocks"]))
    # 照片：source/img/<id>/01.jpg（4:3）＋01_s.jpg（卡片用）放了就自動當封面
    if (ROOT / "img" / pid / "01.jpg").exists():
        p["coverImg"] = f"img/{pid}/01.jpg"
        p["cover"] = f"img/{pid}/01_s.jpg" if (ROOT / "img" / pid / "01_s.jpg").exists() else p["coverImg"]
        cr = re.sub(r"^照片提供[:：]\s*", "", plain(s.get("photoCredit")))
        if not cr: cr = CREDIT_DEFAULT.get(pid, "")
        if pid in OWN_PHOTO: cr = ""
        if cr and not re.search(r"自己|自拍|Mika", cr): p["credit"] = html.escape(cr, quote=False)
    # 詳細設施（後台點選）：{"公共設施": ["停車場（免費）", ...], ...} → [[分類, [項目]], ...]
    FAC_ORDER = ["公共設施", "房內設施", "休閒娛樂", "餐飲", "安全", "服務", "服務語言"]
    fac = s.get("fac") or {}
    if isinstance(fac, dict):
        cats = [c for c in FAC_ORDER if c in fac] + [c for c in fac if c not in FAC_ORDER]
        fg = [[c, [html.escape(plain(t), quote=False) for t in fac[c] if plain(t)]] for c in cats]
        fg = [g for g in fg if g[1]]
        if fg: p["fac"] = fg
    render = HANDMADE.get(pid, "renderSimple")
    body = ", ".join(f"{k}:{js(v)}" for k, v in p.items())
    return f"  {{ {body}, render:{render} }},"

# 正式名稱修正（後台還是舊名稱時，網站自動換成正式名稱）
NAME_FIX = {"r9": [("R9 貨櫃屋", "HOTEL R9 The Yard")], "cuncyue": [("宜蘭五星溫泉酒店", "村却國際溫泉酒店")]}
# 網址代號修正（後台 slug 沒填、文件 id 是亂碼時，網站用這個好記的網址）
SLUG_FIX = {"xqba7m04i95vvn3gn86j": "cuncyue"}
# 左右滑動相簿（12-09）：sec＝放在哪個大標底下
GALLERY = {
    "cuncyue": [
        dict(sec="房型與空間", title="家庭客房", ratio="16/9", imgs=["img/cuncyue/h%d.jpg"%i for i in range(1,10)],
             caps=[["家庭客房", "落地窗外就是陽台，房間一樣看得到蘭陽平原。"], ["兩張雙人床", "兩張雙人床，一家四口睡剛剛好。"], ["沙發小桌", "床邊還有沙發和小桌子，可以坐著聊天、吃點心。"], ["雙洗手台", "這間很不錯的是還有雙洗手台，早上大家一起梳洗不用排隊。"], ["窗邊湯池", "房內湯池就在大窗旁邊，邊泡湯邊看風景。"], ["泡湯看出去", "從湯池看出去的景色，一整片蘭陽平原。"], ["陽台景色", "陽台看出去也是一整片景色。"], ["冰箱＆熱水壺", "冰箱、熱水壺、礦泉水和茶包都有。"], ["書桌", "書桌旁邊有檯燈和插座。"]]),
        dict(sec="房型與空間", title="雙面大景觀星隅客房", ratio="4/3", imgs=[f"img/cuncyue/s{i}.jpg" for i in range(1, 8)],
        text="約 18 坪，兩張雙人床，房內有雙湯池。兩面都是大窗，躺在床上、泡湯、連上廁所都看得到蘭陽平原。",
        note="買這次團購專案，平日（週一～四）有機會直接升等這間（限量，跨年、春節除外）"),
        {"sec": "設施與餐食", "title": "晚餐｜名廚百匯 buffet", "ratio": "1/1", "imgs": ["img/cuncyue/d1.jpg", "img/cuncyue/d2.jpg", "img/cuncyue/d3.jpg", "img/cuncyue/d14.jpg", "img/cuncyue/d4.jpg", "img/cuncyue/d5.jpg", "img/cuncyue/d6.jpg", "img/cuncyue/d7.jpg", "img/cuncyue/d11.jpg", "img/cuncyue/d12.jpg", "img/cuncyue/d13.jpg", "img/cuncyue/d8.jpg", "img/cuncyue/d9.jpg", "img/cuncyue/d10.jpg"], "caps": [["用餐環境", "餐廳空間很大，天花板一整片球燈，座位之間也很寬敞，一家人坐起來不擁擠。"], ["一長排任你挑", "一泊二食的晚餐是名廚百匯 buffet，料理種類超多，大家各自選喜歡的吃，帶小孩或長輩都很適合。"], ["必喝牛肉湯", "牛肉會先快速燙過，再沖入熱湯，所以湯頭非常鮮，也不會有很多普林。"], ["大塊烤牛肉", "整塊烤好的牛肉切成厚片，粉嫩的熟度看了就很想多拿幾片。"], ["暖胃系", "藥膳羊肉，還有燉煮的海鮮料理，冬天來吃剛剛好。"], ["下飯系", "醬香濃郁的肉料理、黑胡椒炒蟹，配白飯一碗接一碗。"], ["小朋友最愛", "招牌唐揚雞、奶油海鮮義大利麵。"], ["冷盤區", "煙燻鮭魚、煙燻鴨胸，搭洋蔥一起吃很清爽。"], ["生魚片", "鮭魚、旗魚都是現切的厚片。"], ["生魚片＆壽司", "黃金魚，還有海苔壽司。"], ["現捏握壽司", "一整排握壽司，鮭魚、炙燒的都有，師傅會一直補。"], ["台式經典", "蔥油白斬雞，還有蒲燒口味的魚片，口味很家常。"], ["蔬菜料理", "烤南瓜時蔬、麻油猴頭菇。"], ["最後來點甜的", "藍莓慕斯、乳酪蛋糕，一口一個剛剛好。"]]},
        {"sec": "設施與餐食", "title": "早餐｜明廚百匯 6:30～12:30", "ratio": "1/1", "imgs": ["img/cuncyue/b1.jpg", "img/cuncyue/b2.jpg", "img/cuncyue/b3.jpg", "img/cuncyue/b4.jpg", "img/cuncyue/b5.jpg", "img/cuncyue/b6.jpg", "img/cuncyue/b7.jpg", "img/cuncyue/b8.jpg", "img/cuncyue/b9.jpg"], "caps": [["早餐吃到 12:30", "早餐從 6:30 供應到 12:30，我們就是睡飽、又去泡完湯才去吃的。早上也有牛肉湯喔！"], ["蒸籠點心", "肉圓、叉燒包，都放在蒸籠裡保溫。肉圓真的很好吃，一定要拿！"], ["中西都有", "饅頭、可頌，想吃中式或西式都可以。"], ["蛋料理", "皮蛋、溫泉蛋，配粥剛剛好。"], ["台式早餐", "油飯、小卷，很有宜蘭味。"], ["家常熱菜", "滷味、烤南瓜。"], ["蔬菜", "炒高麗菜、四季豆。"], ["冷盤", "螺旋麵沙拉、黑胡椒肉片。"], ["飯後水果", "火龍果、哈密瓜、柳橙，放在冰台上冰冰涼涼的。"]]},
        dict(sec="設施與餐食", title="一樓免費遊戲區＆休息區", ratio="16/9", imgs=[f"img/cuncyue/f{i}.jpg" for i in range(1,13)],
             caps=[["免費遊戲區", "一樓的遊戲設施全部免費玩，我不同時間來，人都很多！"], ["投籃機", "投籃機好幾台並排，大人小孩都在比分數。"], ["賽車遊戲機", "兩台賽車機台並排，可以一起對戰。"], ["撞球", "一張完整的撞球桌，大人也玩得很開心。"], ["桌上冰球", "桌上冰球，兩個人就能對打。"], ["智高實驗室", "一整區的智高積木，牆上可以自己拼軌道。"], ["拼軌道", "小朋友可以把零件插在牆上，自己做出一條軌道。"], ["一整面積木牆", "積木零件一箱一箱放好，隨手就能拿來拼。"], ["小小孩也有空間", "旁邊還有兒童桌椅和彩色跑道，小小孩也有自己的地方。"], ["免費租借 Switch", "Switch 可以免費租借，接上電視就能一起玩。"], ["還是最新的 Switch 2", "而且給的是最新機型 Switch 2！"], ["休息區", "休息區有免費的餅乾、飲料可以拿，玩累了可以在這邊坐一下。"]]),
        dict(sec="設施與餐食", title="五樓 遊戲室＆健身房", ratio="16/9", imgs=[f"img/cuncyue/g{i}.jpg" for i in range(1,7)],
             caps=[["五樓櫃檯", "五樓是休閒樓層，一上來就是櫃檯。"], ["家長休息區", "家長休息區有桌椅、沙發，小朋友在玩，大人可以在旁邊坐著等。"], ["孩童遊戲室", "孩童遊戲室有攀爬架和大球，大一點的小朋友可以在這裡放電。"], ["幼童遊戲室", "地上鋪了軟墊，有搖搖馬、小沙發和繪本，適合年紀比較小的小朋友。"], ["小小孩專區", "蜂巢造型的小屋旁邊還有小溜滑梯。"], ["健身房", "有跑步機、滑步機和啞鈴，想運動也可以來。"]]),
        dict(sec="設施與餐食", title="五樓 大眾池泡湯區", ratio="16/9", imgs=["img/cuncyue/p%d.jpg"%i for i in [1,2,3,4,5,6,7,8,9,13,10,11,12]],
             caps=[["裸湯＆穿泳衣", "大眾池分成裸湯和穿泳衣的湯，門口指示牌寫得很清楚，不怕走錯。"], ["女湯", "男湯、女湯分開，女湯是櫻花圖案的門簾。"], ["男湯", "男湯是竹子圖案的門簾。"], ["湯池", "池子有分不同溫度，牌子上有標示中溫池 34～36°C，窗外是一整排綠樹。"], ["穿泳衣的湯池", "穿泳衣的湯池，小朋友也可以一起泡。"], ["休息區", "泡完湯出來有休息區，一整排沙發可以坐著休息。"], ["感應式置物櫃", "置物櫃是感應式的，"], ["上衣下鞋", "上層放衣物，下層放鞋子。"], ["淋浴間", "淋浴間一間一間隔開，洗髮、沐浴用品都有準備。"], ["浴帽", "浴帽也有準備，直接拿來用就好。"], ["還有脫水機", "還有脫水機！濕泳衣丟進去脫一下，帶回去就不會滴水。"], ["吹頭髮的地方", "吹頭髮的地方很大，一整排鏡子和座位。"], ["吹風機＆乳液", "桌上有吹風機，還有艾草乳液可以擦。"]]),
        dict(sec="設施與餐食", title="戶外游泳池＆戲水池", ratio="16/9", imgs=["img/cuncyue/o%d.jpg"%i for i in range(1,4)],
             caps=[["戶外泳池", "大眾池另一個門出來就是戶外區，抬頭就是村却的大樓。"], ["戶外游泳池", "游泳池旁邊有一排椅子可以坐。我們去的那天天氣比較冷，沒有玩到水有點可惜，小朋友就各自回湯屋泡湯。"], ["戲水池", "旁邊還有戲水池，周圍種了一排椰子樹，可以看到市區的景色。"]]),
        dict(sec="設施與餐食", title="頂樓星空酒吧", imgs=["img/cuncyue/02.jpg", "img/cuncyue/03.jpg", "img/cuncyue/04.jpg", "img/cuncyue/05.jpg"],
        text="晚上來村却頂樓的星空酒吧，可以坐在戶外喝杯調酒、吃點宵夜，順便看看羅東夜景。想看夕陽可以傍晚來，白天天氣好時，還能遠遠看到龜山島。",
        note="住客低消 每人 NT$400＋10% 服務費｜本次團購 可折抵酒吧消費 NT$200"),
        dict(sec="附近景點", title="交通很方便", ratio="16/9", imgs=["img/cuncyue/t1.jpg", "img/cuncyue/t2.jpg"],
             caps=[["羅東轉運站", "交通很方便，搭客運來的話，羅東轉運站離飯店很近。"], ["羅東車站", "搭火車的話，羅東車站也在附近。不管是自己開車還是搭車來都很方便。"]])],
}
# 團購方案（後台還沒有團購欄位前，先填在這裡）。時間用台灣時間；plans＝[方案名, 說明, 團購價, 原價(0=不顯示)]
GROUP = {
    "cuncyue": dict(start="2026-12-09T00:00:00+08:00", end="2026-12-24T23:59:59+08:00",
        title="村却國際溫泉酒店｜冬季家庭團購", tag="2 大送 2 小", hl="2 大送 2 小（0～11 歲）・平日每房價格",
        plans=[["一泊一食", "含百匯早午餐", 6400, 11760], ["一泊二食", "含百匯早午餐＋晚餐", 7900, 14360]],
        perks=["升等家庭客房，平日限量升等星隅客房", "每房傳藝中心門票 2 張＋每位成人星空酒吧券 1 張", "贈當日壽星蛋糕（請於加價購註明）"],
        stay="2027/2/28", stayNote="含跨年過年", warn="超過 2 大 2 小或小孩超過 11 歲，需加人加價。沒有加床服務，請自行評估床位睡不睡得下。",
        note="假日、連假需加價。完整內容與專案說明，請以團購頁面為準。",
        link="https://tlathena.ec-hotel.net/webhotel-v4/0761/rmProjects/0367/lucky"),
}

# 商家已同意、照片全由商家提供的住宿（後台「照片來源」沒填時也自動標註）
CREDIT_DEFAULT = {}
# LINE 連結修正（後台連結填錯時，網站以這裡為準）
LINE_FIX = {"guipu": "https://line.me/R/ti/p/@gp123"}
# 電話（後台還沒有電話欄位前，先填在這裡；後台有 phone 欄位時也會讀）
PHONE_FIX = {}
# 房間配置（後台只有描述、沒有各房型間數時，網站以這裡為準）
# 附近景點補充（後台沒填的，Mika 2026-12-09 確認：沒照片就用原本的列表）
NEARBY_ADD = {"cuncyue": [
    dict(name="羅東夜市", dist="約 800 公尺"),
    dict(name="國立傳統藝術中心", group="景點"),
    dict(name="羅東林業文化園區", group="景點", dist="約 1.2 公里"),
    dict(name="羅東運動公園", group="景點"),
    dict(name="中興文化創意園區", group="景點"),
]}
ROOM_FIX = {"yunxiu": "四人房×2、雙人房×3", "jinshi": "四人房×1、雙人房×4"}

# Mika 在對話中說「可以上線」的住宿（後台狀態還沒改成已上線時，網站仍當作已上線）
LIVE = {"guipu", "hakuna", "yunxiu", "Papoaharbor", "cuncyue"}

# Mika 自拍（已加浮水印）的封面：就算後台「照片來源」寫商家，也不標「照片提供」
OWN_PHOTO = {"cuncyue", "yunxiu", "guipu", "Papoaharbor", "paboshe"}  # 雲岫 11-28 改用 Mika 自拍照（浮水印），不再標照片提供

def default_ask(s):
    t = f"您好，我是從「Mika今晚住這裡」看到{s['name'].strip()}的資訊！\n\n想詢問＿＿月＿＿日\n＿＿位大人、＿＿位小孩，是否還有空房？"
    return t + (f"\n\n也想請問使用優惠碼 {s['code'].strip()} 的價格，謝謝！" if ok(s.get("code")) else "\n\n謝謝！")

def replace_block(src, name, body):
    pat = re.compile(rf"(/\* <後台產生：{name}> \*/\n)(.*?)(\s*/\* </後台產生：{name}> \*/)", re.S)
    if not pat.search(src): sys.exit(f"找不到區塊：{name}")
    return pat.sub(lambda m: m.group(1) + body + m.group(3), src)

def main(path):
    docs = json.load(open(path, encoding="utf-8"))
    stays = [(SLUG_FIX.get(d["data"].get("slug") or d["id"], d["data"].get("slug") or d["id"]), clean(d["data"])) for d in docs if plain(d["data"].get("name"))]
    stays.sort(key=lambda x: -(x[1].get("order") or 0))
    src = SRC.read_text(encoding="utf-8")
    old_tags = {m.group(1): json.loads(m.group(2)) for m in re.finditer(r'\{ id:"([^"]+)".*?tags:(\[[^\]]*\])', src)}
    posts, deals, copies = [], [], []
    for pid, s in stays:
        if pid in HANDMADE:   # 手工版：保留原本那一筆，只更新優惠與文案
            pass
        else:
            posts.append(post_entry(pid, s, old_tags.get(pid)))
        if pid in GROUP:
            g = GROUP[pid]
            deals.append(f'  {{ post:{js(pid)}, type:"團購", start:Date.parse({js(g["start"])}), end:Date.parse({js(g["end"])}), '
                         f'title:{js(g["title"])}, tag:{js(g["tag"])}, hl:{js(g["hl"])}, plans:{js(g["plans"])}, perks:{js(g["perks"])}, '
                         f'stay:{js(g["stay"])}, stayNote:{js(g.get("stayNote",""))}, warn:{js(g.get("warn",""))}, note:{js(g["note"])}, link:{js(g["link"])}, perk:"" }},')
        if ok(s.get("code")) and s.get("deal") not in ("已結束",):
            note = plain(s.get("codeNote")).replace("輸入折扣碼享 ", "").replace("輸入折扣碼享", "")
            line = f"專屬折扣碼 {s['code'].strip()}" + (f" · {note}" if note else "")
            deals.append(f'  {{ post:{js(pid)}, type:"折扣碼", start:0, end:Infinity, code:{js(s["code"].strip())}, line:{js(line)} }},')
        if ok(s.get("lineUrl")):
            copies.append(f'  {js(pid + "-ask")}: {js(s.get("askText") or default_ask(s))},')
        if ok(s.get("shareText")):
            copies.append(f'  {js(pid + "-share")}: {js(s["shareText"])},')
    src = replace_block(src, "文章", "\n".join(posts))
    src = replace_block(src, "優惠", "\n".join(deals))
    src = replace_block(src, "文案", "\n".join(copies))
    SRC.write_text(src, encoding="utf-8")
    print(f"文章 {len(posts)} 篇（另有手工版 {len([p for p,_ in stays if p in HANDMADE])} 篇）、優惠 {len(deals)} 筆、文案 {len(copies)} 段")

if __name__ == "__main__":
    main(sys.argv[1])
