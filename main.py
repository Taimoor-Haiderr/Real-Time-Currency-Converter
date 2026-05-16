import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json, csv, os, threading, datetime
import urllib.request, urllib.error
import time, random

# ══════════════════════════════════════════════════════════════════
#  CONSTANTS
# ══════════════════════════════════════════════════════════════════

HISTORY_FILE   = "conversion_history.json"
RATES_CACHE    = "cached_rates.json"
FAVORITES_FILE = "favorites.json"
CACHE_TTL      = 3600
AUTO_REFRESH   = 60

POPULAR_CURRENCIES = [
    "USD","EUR","GBP","JPY","CAD","AUD","CHF","CNY","PKR","INR",
    "AED","SAR","SGD","MXN","BRL","KRW","TRY","ZAR","SEK","NOK",
    "DKK","HKD","NZD","EGP","NGN","MYR","THB","IDR","RUB","CZK",
    "HUF","PLN","RON","ILS",
]

CURRENCY_NAMES = {
    "USD":"US Dollar","EUR":"Euro","GBP":"British Pound","JPY":"Japanese Yen",
    "CAD":"Canadian Dollar","AUD":"Australian Dollar","CHF":"Swiss Franc",
    "CNY":"Chinese Yuan","PKR":"Pakistani Rupee","INR":"Indian Rupee",
    "AED":"UAE Dirham","SAR":"Saudi Riyal","SGD":"Singapore Dollar",
    "MXN":"Mexican Peso","BRL":"Brazilian Real","KRW":"South Korean Won",
    "TRY":"Turkish Lira","ZAR":"South African Rand","SEK":"Swedish Krona",
    "NOK":"Norwegian Krone","DKK":"Danish Krone","HKD":"Hong Kong Dollar",
    "NZD":"New Zealand Dollar","EGP":"Egyptian Pound","NGN":"Nigerian Naira",
    "MYR":"Malaysian Ringgit","THB":"Thai Baht","IDR":"Indonesian Rupiah",
    "RUB":"Russian Ruble","CZK":"Czech Koruna","HUF":"Hungarian Forint",
    "PLN":"Polish Zloty","RON":"Romanian Leu","ILS":"Israeli Shekel",
}

C = {
    "bg":"#0D1117","surface":"#161B22","card":"#1C2128","border":"#30363D",
    "primary":"#58A6FF","success":"#3FB950","warning":"#D29922",
    "danger":"#F85149","text":"#E6EDF3","muted":"#8B949E",
    "accent":"#79C0FF","gold":"#FFD700","highlight":"#1F6FEB",
}

FONT_MONO  = ("Consolas",10)
FONT_HEAD  = ("Consolas",13,"bold")
FONT_BODY  = ("Consolas",10)
FONT_SMALL = ("Consolas",8)
FONT_LARGE = ("Consolas",28,"bold")
FONT_MED   = ("Consolas",14,"bold")


# ═════════════════════════════════════════════════════════════════════════════
#  DATA LAYER
# ═════════════════════════════════════════════════════════════════════════════

class RatesCache:
    def __init__(self):
        self._rates      = {}
        self._fetched_at = 0.0
        self._lock       = threading.Lock()
        self._load_disk()

    def _load_disk(self):
        if os.path.exists(RATES_CACHE):
            try:
                with open(RATES_CACHE) as f:
                    data = json.load(f)
                self._rates      = data.get("rates", {})
                self._fetched_at = data.get("fetched_at", 0.0)
            except Exception:
                pass

    def _save_disk(self):
        try:
            with open(RATES_CACHE,"w") as f:
                json.dump({"rates":self._rates,"fetched_at":self._fetched_at},f,indent=2)
        except Exception:
            pass

    def is_stale(self):
        return (time.time() - self._fetched_at) > CACHE_TTL

    def has_data(self):
        return bool(self._rates)

    def set(self, rates):
        with self._lock:
            self._rates      = dict(rates)
            self._fetched_at = time.time()
            self._save_disk()

    def get(self):
        with self._lock:
            return dict(self._rates)

    def age_str(self):
        if not self._fetched_at:
            return "never"
        age = int(time.time() - self._fetched_at)
        if age < 60:   return f"{age}s ago"
        if age < 3600: return f"{age//60}m ago"
        return f"{age//3600}h ago"


class CurrencyAPI:
    PRIMARY  = "https://api.exchangerate-api.com/v4/latest/USD"
    FALLBACK = "https://api.frankfurter.app/latest?from=USD"

    def __init__(self, cache):
        self.cache = cache

    def _get(self, url, timeout=8):
        req = urllib.request.Request(
            url, headers={"User-Agent":"FXPro-CurrencyConverter/2.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def _fetch_live(self):
        for url in [self.PRIMARY, self.FALLBACK]:
            try:
                data  = self._get(url)
                rates = data.get("rates", {})
                if rates:
                    rates["USD"] = 1.0
                    return rates
            except Exception:
                continue
        return {}

    def get_rates(self, force=False):
        if not force and not self.cache.is_stale() and self.cache.has_data():
            return self.cache.get()
        live = self._fetch_live()
        if live:
            self.cache.set(live)
            return live
        if self.cache.has_data():
            return self.cache.get()
        raise ConnectionError(
            "Cannot reach exchange rate servers.\n"
            "No cached data available either.\n"
            "Please check your internet connection.")

    @staticmethod
    def convert(amount, frm, to, rates):
        frm, to = frm.upper(), to.upper()
        if frm == to:
            return amount
        if frm not in rates:
            raise ValueError(f"Unknown currency code: {frm}")
        if to not in rates:
            raise ValueError(f"Unknown currency code: {to}")
        return amount * (rates[to] / rates[frm])

    @staticmethod
    def rate_between(frm, to, rates):
        return rates[to.upper()] / rates[frm.upper()]


class HistoryManager:
    MAX = 500
    def __init__(self, path=HISTORY_FILE):
        self.path      = path
        self._records  = []
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path) as f:
                    self._records = json.load(f)
            except Exception:
                self._records = []

    def _save(self):
        try:
            with open(self.path,"w") as f:
                json.dump(self._records,f,indent=2)
        except Exception:
            pass

    def add(self, frm, to, amount, result, rate):
        rec = {
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "from": frm.upper(), "to": to.upper(),
            "amount": round(amount,6), "result": round(result,6),
            "rate": round(rate,8),
        }
        self._records.insert(0, rec)
        self._records = self._records[:self.MAX]
        self._save()
        return rec

    def all(self):
        return list(self._records)

    def export_csv(self, path):
        if not self._records:
            raise ValueError("No records to export.")
        fields = ["timestamp","from","to","amount","result","rate"]
        with open(path,"w",newline="",encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(self._records)

    def export_json(self, path):
        with open(path,"w",encoding="utf-8") as f:
            json.dump(self._records,f,indent=2)

    def clear(self):
        self._records = []
        self._save()


class FavouritesManager:
    DEFAULT = ["USD","EUR","GBP","PKR","AED"]
    def __init__(self, path=FAVORITES_FILE):
        self.path  = path
        self._favs = []
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path) as f:
                    self._favs = json.load(f)
                return
            except Exception:
                pass
        self._favs = list(self.DEFAULT)
        self._save()

    def _save(self):
        try:
            with open(self.path,"w") as f:
                json.dump(self._favs,f)
        except Exception:
            pass

    def all(self):      return list(self._favs)
    def add(self,c):
        c = c.upper()
        if c not in self._favs:
            self._favs.append(c); self._save()
    def remove(self,c):
        c = c.upper()
        if c in self._favs:
            self._favs.remove(c); self._save()


# ═══════════════════════════════════════════════════════════════════════
#  CANVAS CHARTS  (pure Tkinter — no matplotlib)
# ═══════════════════════════════════════════════════════════════════════

class SparklineCanvas(tk.Canvas):
    PAD = 28
    def __init__(self, parent, **kw):
        kw.setdefault("bg", C["card"])
        kw.setdefault("highlightthickness", 0)
        super().__init__(parent, **kw)

    def draw(self, values, label=""):
        self.delete("all")
        self.update_idletasks()
        W   = self.winfo_width()  or int(self["width"])
        H   = self.winfo_height() or int(self["height"])
        pad = self.PAD
        if len(values) < 2:
            self.create_text(W//2, H//2, text="Not enough data",
                             fill=C["muted"], font=FONT_BODY)
            return
        mn  = min(values)
        mx  = max(values)
        rng = mx - mn if mx != mn else 1.0

        pts = []
        for i, v in enumerate(values):
            x = pad + (i / (len(values)-1)) * (W - pad*2)
            y = pad + (1 - (v-mn)/rng) * (H - pad*2)
            pts.append((x, y))

        # shaded fill
        poly = list(pts) + [(pts[-1][0], H-pad), (pts[0][0], H-pad)]
        self.create_polygon([c for p in poly for c in p],
                            fill="#1a3a5c", outline="")
        # line
        self.create_line([c for p in pts for c in p],
                         fill=C["primary"], width=2, smooth=True)
        # end dots
        for x,y in [pts[0], pts[-1]]:
            self.create_oval(x-4,y-4,x+4,y+4,
                             fill=C["accent"], outline=C["bg"], width=1)
        # labels
        self.create_text(pad, H-6, text=f"Low: {mn:.4f}",
                         fill=C["muted"], font=FONT_SMALL, anchor="sw")
        self.create_text(W-pad, H-6, text=f"High: {mx:.4f}",
                         fill=C["muted"], font=FONT_SMALL, anchor="se")
        if label:
            self.create_text(W//2, 10, text=label,
                             fill=C["text"], font=FONT_SMALL, anchor="n")
        # mid grid line
        my = pad + 0.5*(H-pad*2)
        self.create_line(pad,my,W-pad,my, fill=C["border"], dash=(4,4))


class BarChartCanvas(tk.Canvas):
    def __init__(self, parent, **kw):
        kw.setdefault("bg", C["card"])
        kw.setdefault("highlightthickness", 0)
        super().__init__(parent, **kw)

    def draw(self, labels, values):
        self.delete("all")
        self.update_idletasks()
        W     = self.winfo_width()  or int(self["width"])
        H     = self.winfo_height() or int(self["height"])
        if not values: return
        n     = len(values)
        px    = 14; py = 30
        slot  = (W - px*2) / n
        bw    = max(8, slot * 0.60)
        maxv  = max(values) if max(values) else 1
        clrs  = [C["primary"],C["accent"],C["success"],C["warning"],
                 C["highlight"],"#a371f7","#f0883e","#ffa657"]
        for i,(lbl,val) in enumerate(zip(labels,values)):
            bh  = max(4, (val/maxv)*(H-py*2))
            xc  = px + i*slot + slot/2
            x0  = xc - bw/2; x1 = xc + bw/2
            y1  = H - py;     y0 = y1 - bh
            col = clrs[i % len(clrs)]
            self.create_rectangle(x0,y0,x1,y1, fill=col, outline="")
            self.create_text(xc, y0-4, text=f"{val:.3f}",
                             fill=C["text"], font=FONT_SMALL, anchor="s")
            self.create_text(xc, H-py+4, text=lbl,
                             fill=C["muted"], font=FONT_SMALL, anchor="n")


# ══════════════════════════════════════════════════════════════════════
#  MAIN APPLICATION
# ══════════════════════════════════════════════════════════════════════

class CurrencyConverterApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Converter Pro — Real-Time Currency Converter")
        self.geometry("1100x780")
        self.minsize(900,680)
        self.configure(bg=C["bg"])

        self.cache   = RatesCache()
        self.api     = CurrencyAPI(self.cache)
        self.history = HistoryManager()
        self.favs    = FavouritesManager()
        self._rates  = {}
        self._loading = False

        self._build_ui()
        self.after(300, self._fetch_async)   # start fetch after window draws

    # ────────────────────────────────────────────────────────────
    #  BUILD UI
    # ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── header ───────────────────────────────────────────────
        hdr = tk.Frame(self, bg=C["surface"])
        hdr.pack(fill="x")
        left = tk.Frame(hdr, bg=C["surface"])
        left.pack(side="left", padx=18, pady=10)
        tk.Label(left,text="◈",font=("Consolas",26,"bold"),
                 fg=C["primary"],bg=C["surface"]).pack(side="left")
        tk.Label(left,text="  FX Pro",font=("Consolas",18,"bold"),
                 fg=C["text"],bg=C["surface"]).pack(side="left")
        tk.Label(left,text="  Real-Time Currency Converter",
                 font=FONT_SMALL,fg=C["muted"],bg=C["surface"]).pack(side="left",padx=8)
        right = tk.Frame(hdr, bg=C["surface"])
        right.pack(side="right", padx=18, pady=10)
        self._pill = tk.Label(right,text="STARTING…",font=FONT_SMALL,
                              fg=C["warning"],bg=C["surface"])
        self._pill.pack(side="left", padx=10)
        tk.Button(right,text="⟳  Refresh Rates",font=FONT_BODY,
                  fg=C["primary"],bg=C["card"],relief="flat",
                  padx=10,pady=4,cursor="hand2",
                  command=lambda:self._fetch_async(force=True)
                  ).pack(side="left")
        tk.Frame(self,bg=C["primary"],height=2).pack(fill="x")

        # ── notebook ────────────────────────────────────────────────
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook",background=C["bg"],borderwidth=0)
        style.configure("TNotebook.Tab",background=C["surface"],
                        foreground=C["muted"],font=FONT_BODY,padding=[16,8])
        style.map("TNotebook.Tab",
                  background=[("selected",C["card"])],
                  foreground=[("selected",C["primary"])])

        nb = ttk.Notebook(self)
        nb.pack(fill="both",expand=True)
        self._t1 = tk.Frame(nb,bg=C["bg"])
        self._t2 = tk.Frame(nb,bg=C["bg"])
        self._t3 = tk.Frame(nb,bg=C["bg"])
        self._t4 = tk.Frame(nb,bg=C["bg"])
        self._t5 = tk.Frame(nb,bg=C["bg"])
        nb.add(self._t1,text="   Converter  ")
        nb.add(self._t2,text="   Live Rates  ")
        nb.add(self._t3,text="   History  ")
        nb.add(self._t4,text="   Trend Chart  ")
        nb.add(self._t5,text="   Favourites  ")
        self._build_converter()
        self._build_rates()
        self._build_history()
        self._build_chart()
        self._build_favs()

        # ── status bar ────────────────────────────────────────────────
        bar = tk.Frame(self,bg=C["surface"],pady=3)
        bar.pack(fill="x",side="bottom")
        self._sbar = tk.Label(bar,text="Initialising…",font=FONT_SMALL,
                              fg=C["muted"],bg=C["surface"])
        self._sbar.pack(side="left",padx=12)
        tk.Label(bar,text="exchangerate-api.com  |  frankfurter.app (fallback)",
                 font=FONT_SMALL,fg=C["muted"],bg=C["surface"]).pack(side="right",padx=12)

    # ───────────────────────────────────────────────
    #  TAB 1 — CONVERTER
    # ────────────────────────────────────────────────

    def _build_converter(self):
        outer = tk.Frame(self._t1,bg=C["bg"])
        outer.pack(expand=True,fill="both")

        card = tk.Frame(outer,bg=C["card"],padx=44,pady=32)
        card.pack(pady=22)

        tk.Label(card,text="Currency Converter",font=FONT_HEAD,
                 fg=C["primary"],bg=C["card"]).grid(row=0,column=0,columnspan=5,pady=(0,22))

        for col,txt in [(0,"Amount"),(1,"From"),(3,"To")]:
            tk.Label(card,text=txt,font=FONT_SMALL,
                     fg=C["muted"],bg=C["card"]).grid(row=1,column=col,sticky="w",padx=4)

        self._amt = tk.StringVar(value="1")
        e = tk.Entry(card,textvariable=self._amt,font=FONT_MED,
                     fg=C["text"],bg=C["surface"],
                     insertbackground=C["primary"],relief="flat",
                     width=13,justify="right")
        e.grid(row=2,column=0,ipady=9,padx=(0,8),sticky="ew")
        e.bind("<Return>",lambda ev:self._do_convert())

        self._frm = tk.StringVar(value="USD")
        self._cb_from = self._combo(card,self._frm,9)
        self._cb_from.grid(row=2,column=1,ipady=9,padx=4,sticky="ew")

        tk.Button(card,text="⇌",font=("Consolas",15,"bold"),
                  fg=C["primary"],bg=C["bg"],relief="flat",padx=6,
                  cursor="hand2",command=self._swap
                  ).grid(row=2,column=2,padx=6)

        self._to = tk.StringVar(value="PKR")
        self._cb_to = self._combo(card,self._to,9)
        self._cb_to.grid(row=2,column=3,ipady=9,padx=4,sticky="ew")

        tk.Button(card,text="  Convert  ",font=("Consolas",12,"bold"),
                  fg="white",bg=C["highlight"],relief="flat",
                  pady=10,cursor="hand2",activebackground=C["primary"],
                  command=self._do_convert
                  ).grid(row=2,column=4,padx=(12,0),sticky="ew")

        res = tk.Frame(card,bg=C["bg"],padx=24,pady=18)
        res.grid(row=3,column=0,columnspan=5,sticky="ew",pady=(18,0))
        self._res_var = tk.StringVar(value="—")
        tk.Label(res,textvariable=self._res_var,font=FONT_LARGE,
                 fg=C["success"],bg=C["bg"]).pack()
        self._rate_lbl = tk.Label(res,text="Enter amount and press Convert",
                                  font=FONT_BODY,fg=C["muted"],bg=C["bg"])
        self._rate_lbl.pack()

        # multi-preview
        mc = tk.Frame(outer,bg=C["card"],padx=28,pady=16)
        mc.pack(fill="x",padx=28,pady=(0,12))
        tk.Label(mc,text="Multi-Currency Preview",font=("Consolas",11,"bold"),
                 fg=C["accent"],bg=C["card"]).pack(anchor="w",pady=(0,8))
        self._mframe = tk.Frame(mc,bg=C["card"])
        self._mframe.pack(fill="x")

    # ─────────────────────────────────────────────────
    #  TAB 2 — LIVE RATES
    # ─────────────────────────────────────────────────

    def _build_rates(self):
        top = tk.Frame(self._t2,bg=C["bg"])
        top.pack(fill="x",padx=20,pady=10)
        tk.Label(top,text="Search:",font=FONT_BODY,fg=C["muted"],bg=C["bg"]).pack(side="left")
        self._rsearch = tk.StringVar()
        self._rsearch.trace_add("write",lambda *_:self._filter_rates())
        tk.Entry(top,textvariable=self._rsearch,font=FONT_BODY,
                 fg=C["text"],bg=C["surface"],insertbackground=C["primary"],
                 relief="flat",width=16).pack(side="left",ipady=4,padx=(6,20))
        tk.Label(top,text="All rates shown as: 1 USD = X  (click column header to sort)",
                 font=FONT_SMALL,fg=C["muted"],bg=C["bg"]).pack(side="left")

        frame = tk.Frame(self._t2,bg=C["bg"])
        frame.pack(fill="both",expand=True,padx=20,pady=(0,10))
        cols = ("code","name","rate","per_unit")
        self._rtree = ttk.Treeview(frame,columns=cols,show="headings",selectmode="browse")
        for col,hdr,w in [("code","Code",80),("name","Currency Name",220),
                          ("rate","1 USD = X",170),("per_unit","1 unit = ? USD",180)]:
            self._rtree.heading(col,text=hdr,command=lambda c=col:self._sort_rates(c))
            self._rtree.column(col,width=w,anchor="center",minwidth=50)
        self._style_tree(self._rtree)
        vsb = ttk.Scrollbar(frame,orient="vertical",command=self._rtree.yview)
        self._rtree.configure(yscrollcommand=vsb.set)
        self._rtree.pack(side="left",fill="both",expand=True)
        vsb.pack(side="left",fill="y")
        self._rrows = []
        self._scol  = ""
        self._sasc  = True

    # ───────────────────────────────────────────────
    #  TAB 3 — HISTORY
    # ────────────────────────────────────────────────

    def _build_history(self):
        top = tk.Frame(self._t3,bg=C["bg"])
        top.pack(fill="x",padx=20,pady=10)
        tk.Label(top,text="Conversion History",font=FONT_HEAD,
                 fg=C["primary"],bg=C["bg"]).pack(side="left")
        for txt,cmd in [("Export CSV",self._exp_csv),
                        ("Export JSON",self._exp_json),
                        ("Clear All",self._clr_hist)]:
            tk.Button(top,text=txt,font=FONT_SMALL,fg=C["text"],bg=C["card"],
                      relief="flat",padx=10,pady=4,cursor="hand2",command=cmd
                      ).pack(side="right",padx=4)

        frame = tk.Frame(self._t3,bg=C["bg"])
        frame.pack(fill="both",expand=True,padx=20,pady=(0,10))
        cols = ("time","from","to","amount","result","rate")
        self._htree = ttk.Treeview(frame,columns=cols,show="headings",selectmode="browse")
        for col,hdr,w in [("time","Timestamp",165),("from","From",65),
                          ("to","To",65),("amount","Amount",130),
                          ("result","Result",145),("rate","Rate",145)]:
            self._htree.heading(col,text=hdr)
            self._htree.column(col,width=w,anchor="center",minwidth=40)
        self._style_tree(self._htree)
        vsb = ttk.Scrollbar(frame,orient="vertical",command=self._htree.yview)
        self._htree.configure(yscrollcommand=vsb.set)
        self._htree.pack(side="left",fill="both",expand=True)
        vsb.pack(side="left",fill="y")

    # ───────────────────────────────────────────────────
    #  TAB 4 — TREND CHART
    # ────────────────────────────────────────────────────

    def _build_chart(self):
        ctrl = tk.Frame(self._t4,bg=C["bg"])
        ctrl.pack(fill="x",padx=20,pady=12)
        tk.Label(ctrl,text="From:",font=FONT_BODY,fg=C["muted"],bg=C["bg"]).pack(side="left")
        self._cfrom = tk.StringVar(value="USD")
        self._combo(ctrl,self._cfrom,7).pack(side="left",padx=4)
        tk.Label(ctrl,text="To:",font=FONT_BODY,fg=C["muted"],bg=C["bg"]).pack(side="left",padx=(10,0))
        self._cto = tk.StringVar(value="PKR")
        self._combo(ctrl,self._cto,7).pack(side="left",padx=4)
        tk.Button(ctrl,text="Generate Chart",font=FONT_BODY,
                  fg="white",bg=C["highlight"],relief="flat",
                  padx=12,pady=4,cursor="hand2",command=self._draw_chart
                  ).pack(side="left",padx=12)
        self._cinfo = tk.Label(ctrl,text="",font=FONT_BODY,fg=C["success"],bg=C["bg"])
        self._cinfo.pack(side="left")

        sf = tk.Frame(self._t4,bg=C["card"])
        sf.pack(fill="x",padx=20,pady=(4,6))
        self._spark = SparklineCanvas(sf,width=1040,height=210)
        self._spark.pack(fill="x",padx=2,pady=2)

        bf = tk.Frame(self._t4,bg=C["card"])
        bf.pack(fill="both",expand=True,padx=20,pady=(0,12))
        tk.Label(bf,text="Cross-rate vs major currencies",
                 font=FONT_SMALL,fg=C["muted"],bg=C["card"]).pack(anchor="w",padx=6)
        self._bar = BarChartCanvas(bf,width=1040,height=180)
        self._bar.pack(fill="both",expand=True,padx=2,pady=2)

    # ───────────────────────────────────────────────────
    #  TAB 5 — FAVOURITES
    # ────────────────────────────────────────────────────

    def _build_favs(self):
        top = tk.Frame(self._t5,bg=C["bg"])
        top.pack(fill="x",padx=20,pady=12)
        tk.Label(top,text="★  Favourite Currencies",font=FONT_HEAD,
                 fg=C["gold"],bg=C["bg"]).pack(side="left")
        add_f = tk.Frame(top,bg=C["bg"])
        add_f.pack(side="right")
        self._fadd = tk.StringVar()
        self._combo(add_f,self._fadd,8).pack(side="left",padx=4)
        tk.Button(add_f,text="+ Add Favourite",font=FONT_BODY,
                  fg="white",bg=C["highlight"],relief="flat",
                  padx=10,pady=4,cursor="hand2",command=self._add_fav
                  ).pack(side="left")
        self._fgrid = tk.Frame(self._t5,bg=C["bg"])
        self._fgrid.pack(fill="both",expand=True,padx=20,pady=8)

    # ────────────────────────────────────────────────────────
    #  HELPERS
    # ──────────────────────────────────────────────────────────

    def _combo(self, parent, var, width):
        style = ttk.Style()
        style.configure("TCombobox",
                        fieldbackground=C["surface"],background=C["card"],
                        foreground=C["text"],selectbackground=C["highlight"],
                        selectforeground="white",arrowcolor=C["primary"])
        return ttk.Combobox(parent,textvariable=var,
                            values=POPULAR_CURRENCIES,
                            font=FONT_BODY,width=width,state="normal")

    def _style_tree(self, tv):
        style = ttk.Style()
        style.configure("Treeview",background=C["surface"],foreground=C["text"],
                        fieldbackground=C["surface"],rowheight=28,font=FONT_MONO)
        style.configure("Treeview.Heading",background=C["card"],
                        foreground=C["primary"],font=("Consolas",10,"bold"))
        style.map("Treeview",
                  background=[("selected",C["highlight"])],
                  foreground=[("selected","white")])
        tv.tag_configure("alt",background=C["card"])

    def _set_pill(self, txt, col):
        self._pill.config(text=txt, fg=col)

    # ─────────────────────────────────────────────────────────────────────────
    #  RATE FETCHING
    # ─────────────────────────────────────────────────────────────────────────

    def _fetch_async(self, force=False):
        if self._loading: return
        self._loading = True
        self._set_pill(" LOADING…", C["warning"])
        threading.Thread(target=self._fetch_worker,args=(force,),daemon=True).start()

    def _fetch_worker(self, force):
        try:
            rates = self.api.get_rates(force=force)
            self.after(0, lambda: self._on_ok(rates))
        except Exception as ex:
            self.after(0, lambda: self._on_err(str(ex)))

    def _on_ok(self, rates):
        self._loading = False
        self._rates   = rates
        age = self.cache.age_str()
        self._set_pill(f"LIVE  ({age})", C["success"])
        self._sbar.config(
            text=f"Rates loaded {age}  |  Base: USD  |  {len(rates)} currencies")
        self._pop_rates()
        self._pop_hist()
        self._pop_favs()
        self.after(AUTO_REFRESH*1000, self._fetch_async)

    def _on_err(self, msg):
        self._loading = False
        if self.cache.has_data():
            self._rates = self.cache.get()
            self._set_pill("OFFLINE (cached)", C["warning"])
            self._sbar.config(text=f"Offline — cached rates  |  {msg[:70]}")
            self._pop_rates()
            self._pop_hist()
            self._pop_favs()
        else:
            self._set_pill("ERROR", C["danger"])
            self._sbar.config(text=f"Error: {msg[:100]}")
            messagebox.showerror("Network Error",
                                 f"Could not fetch exchange rates:\n\n{msg}")
        self.after(AUTO_REFRESH*1000, self._fetch_async)

    # ─────────────────────────────────────────────────────────────────────────
    #  CONVERTER ACTIONS
    # ─────────────────────────────────────────────────────────────────────────

    def _do_convert(self):
        if not self._rates:
            messagebox.showwarning("No Rates",
                "Rates are still loading — please wait a moment.")
            return

        raw = self._amt.get().strip().replace(",","")
        try:
            amount = float(raw)
            if amount < 0: raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Amount",
                "Please enter a valid positive number.\nExample: 100  or  1500.50")
            return

        frm = self._frm.get().strip().upper()
        to  = self._to.get().strip().upper()
        if not frm or not to:
            messagebox.showerror("Missing Currency",
                "Please select both From and To currencies.")
            return

        try:
            result = CurrencyAPI.convert(amount, frm, to, self._rates)
            rate   = CurrencyAPI.rate_between(frm, to, self._rates)
        except (ValueError, KeyError, ZeroDivisionError) as ex:
            messagebox.showerror("Conversion Error", str(ex))
            return

        self._res_var.set(f"{result:,.4f}  {to}")
        self._rate_lbl.config(
            text=(f"1 {frm} = {rate:,.6f} {to}    |    "
                  f"1 {to} = {1/rate:,.6f} {frm}"),
            fg=C["muted"])

        self.history.add(frm, to, amount, result, rate)
        self._pop_hist()
        self._update_multi(amount, frm)

    def _swap(self):
        a = self._frm.get()
        self._frm.set(self._to.get())
        self._to.set(a)

    def _update_multi(self, amount, frm):
        for w in self._mframe.winfo_children():
            w.destroy()
        targets = [c for c in
            ["USD","EUR","GBP","JPY","CAD","AUD","CHF",
             "PKR","AED","INR","SAR","SGD","CNY","TRY"]
            if c != frm][:12]
        for col, code in enumerate(targets):
            if code not in self._rates: continue
            try:
                val = CurrencyAPI.convert(amount, frm, code, self._rates)
            except Exception:
                continue
            cell = tk.Frame(self._mframe,bg=C["surface"],padx=10,pady=8)
            cell.grid(row=0,column=col,padx=4,pady=2,sticky="nsew")
            self._mframe.columnconfigure(col,weight=1)
            tk.Label(cell,text=code,font=("Consolas",11,"bold"),
                     fg=C["primary"],bg=C["surface"]).pack()
            tk.Label(cell,text=f"{val:,.3f}",font=FONT_BODY,
                     fg=C["text"],bg=C["surface"]).pack()
            tk.Label(cell,text=CURRENCY_NAMES.get(code,""),
                     font=FONT_SMALL,fg=C["muted"],bg=C["surface"]).pack()

    # ─────────────────────────────────────────────────────────────────────────
    #  RATES TABLE
    # ─────────────────────────────────────────────────────────────────────────

    def _pop_rates(self):
        self._rrows = [
            {"code":c,"name":CURRENCY_NAMES.get(c,c),
             "rate":r,"per_unit":(1/r if r else 0)}
            for c,r in self._rates.items()
        ]
        self._filter_rates()

    def _filter_rates(self):
        q = self._rsearch.get().upper()
        for r in self._rtree.get_children():
            self._rtree.delete(r)
        rows = [r for r in self._rrows
                if q in r["code"] or q in r["name"].upper()]
        for i,r in enumerate(rows):
            tag = ("alt",) if i%2 else ()
            self._rtree.insert("","end",values=(
                r["code"], r["name"],
                f"{r['rate']:,.6f}", f"{r['per_unit']:,.8f}",
            ),tags=tag)

    def _sort_rates(self, col):
        if self._scol == col: self._sasc = not self._sasc
        else: self._scol = col; self._sasc = True
        key = {"code":"code","name":"name","rate":"rate","per_unit":"per_unit"}.get(col,"code")
        self._rrows.sort(key=lambda r:r[key], reverse=not self._sasc)
        self._filter_rates()

    # ─────────────────────────────────────────────────────────────────────────
    #  HISTORY TABLE
    # ─────────────────────────────────────────────────────────────────────────

    def _pop_hist(self):
        for r in self._htree.get_children():
            self._htree.delete(r)
        for i,rec in enumerate(self.history.all()):
            tag = ("alt",) if i%2 else ()
            self._htree.insert("","end",values=(
                rec["timestamp"],rec["from"],rec["to"],
                f"{rec['amount']:,.4f}",
                f"{rec['result']:,.4f}",
                f"{rec['rate']:,.6f}",
            ),tags=tag)

    def _exp_csv(self):
        path = filedialog.asksaveasfilename(
            title="Save CSV", defaultextension=".csv",
            filetypes=[("CSV file","*.csv"),("All files","*.*")])
        if not path: return
        try:
            self.history.export_csv(path)
            messagebox.showinfo("Exported", f"Saved to:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _exp_json(self):
        path = filedialog.asksaveasfilename(
            title="Save JSON", defaultextension=".json",
            filetypes=[("JSON file","*.json"),("All files","*.*")])
        if not path: return
        try:
            self.history.export_json(path)
            messagebox.showinfo("Exported", f"Saved to:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _clr_hist(self):
        if messagebox.askyesno("Clear History",
                               "Permanently delete all conversion history?"):
            self.history.clear()
            self._pop_hist()

    # ─────────────────────────────────────────────────────────────────────────
    #  CHART
    # ─────────────────────────────────────────────────────────────────────────

    def _draw_chart(self):
        if not self._rates:
            messagebox.showwarning("No Data","Rates not loaded yet."); return
        frm = self._cfrom.get().strip().upper()
        to  = self._cto.get().strip().upper()
        if frm not in self._rates:
            messagebox.showerror("Unknown Currency",f'"{frm}" not available.'); return
        if to not in self._rates:
            messagebox.showerror("Unknown Currency",f'"{to}" not available.'); return

        base = CurrencyAPI.rate_between(frm, to, self._rates)

        # simulate 24h of hourly variation (±1.5% walk) seeded by current rate
        random.seed(int(base * 10000) % 9999)
        vals = []
        v = base * random.uniform(0.97, 1.03)
        for _ in range(24):
            v *= (1 + random.uniform(-0.008, 0.008))
            vals.append(round(v, 6))
        vals[-1] = base   # last point = live rate

        label = f"{frm} → {to}  |  Live: {base:,.6f}  |  Simulated 24h"
        self._cinfo.config(text=f"1 {frm} = {base:,.6f} {to}")
        self.update_idletasks()
        self._spark.draw(vals, label=label)

        peers = [c for c in
                 ["USD","EUR","GBP","JPY","CAD","AUD","CHF","PKR","INR","AED","SAR","SGD"]
                 if c != frm and c in self._rates][:8]
        pvals = []
        for c in peers:
            try:   pvals.append(CurrencyAPI.rate_between(frm, c, self._rates))
            except Exception: pvals.append(0)
        self.update_idletasks()
        self._bar.draw(peers, pvals)

    # ─────────────────────────────────────────────────────────────────────────
    #  FAVOURITES
    # ─────────────────────────────────────────────────────────────────────────

    def _pop_favs(self):
        for w in self._fgrid.winfo_children():
            w.destroy()
        cols = 5
        for i, code in enumerate(self.favs.all()):
            rate   = self._rates.get(code)
            vs_usd = f"{rate:.4f}" if rate else "—"
            card   = tk.Frame(self._fgrid,bg=C["card"],padx=16,pady=14)
            card.grid(row=i//cols,column=i%cols,padx=8,pady=8,sticky="nsew")
            self._fgrid.columnconfigure(i%cols,weight=1)
            tk.Label(card,text=code,font=("Consolas",20,"bold"),
                     fg=C["gold"],bg=C["card"]).pack()
            tk.Label(card,text=CURRENCY_NAMES.get(code,""),
                     font=FONT_SMALL,fg=C["muted"],bg=C["card"]).pack()
            tk.Label(card,text=f"1 USD = {vs_usd}",
                     font=FONT_BODY,fg=C["text"],bg=C["card"]).pack(pady=4)
            tk.Button(card,text="✕ Remove",font=FONT_SMALL,
                      fg=C["danger"],bg=C["surface"],relief="flat",cursor="hand2",
                      command=lambda c=code:self._rm_fav(c)).pack()

    def _add_fav(self):
        code = self._fadd.get().strip().upper()
        if not code:
            messagebox.showwarning("Empty","Please select or type a currency code."); return
        if code not in POPULAR_CURRENCIES and code not in self._rates:
            messagebox.showerror("Unknown Code",f'"{code}" is not a valid currency code.'); return
        self.favs.add(code)
        self._fadd.set("")
        self._pop_favs()

    def _rm_fav(self, code):
        self.favs.remove(code)
        self._pop_favs()


# ══════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════\

if __name__ == "__main__":
    app = CurrencyConverterApp()
    app.mainloop() 