"""Writes a Tableau workbook (.twb) and a package with its data (.twbx).

The data is stored as Hyper extracts, because Tableau Public opens nothing else. The .twb reads them
from Tableau/data next to it, so the folder can be moved anywhere. Needs: pip install -r requirements-tableau.txt
"""
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import pandas as pd
from tableauhyperapi import Connection, CreateMode, HyperProcess, Inserter, SqlType, TableDefinition, TableName, Telemetry

ROOT = Path(__file__).resolve().parents[1]
BLUE, ORANGE = "#257de0", "#f47230"
KIND = {"string": ("dimension", "nominal", "nk"), "date": ("dimension", "ordinal", "ok"), "integer": ("measure", "quantitative", "qk"), "real": ("measure", "quantitative", "qk")}
AGG = {"none": "None", "sum": "Sum", "avg": "Avg", "tmn": "Month-Trunc", "usr": "User"}


class Source:
    """One CSV file. columns: name -> (type, caption, number format); calcs: name -> (formula, caption, format).
    colors: dimension -> {value: hex colour}."""

    def __init__(self, key, caption, frame, columns, calcs=None, dimensions=(), colors=None):
        self.key, self.id, self.caption, self.frame = key, f"federated.{key}", caption, frame[list(columns)]
        self.columns, self.calcs, self.dimensions, self.colors = columns, calcs or {}, set(dimensions), colors or {}

    def column(self, name):
        if name in self.calcs:
            formula, caption, fmt = self.calcs[name]
            return f"<column caption={quoteattr(caption)} datatype='real' default-format={quoteattr(fmt)} name='[{name}]' role='measure' type='quantitative'><calculation class='tableau' formula={quoteattr(formula)} /></column>"
        dtype, caption, fmt = self.columns[name]
        role, kind, _ = KIND[dtype]
        if name in self.dimensions:
            role, kind = "dimension", "ordinal"
        extra = f" default-format={quoteattr(fmt)}" if fmt else ""
        return f"<column caption={quoteattr(caption)} datatype='{dtype}'{extra} name='[{name}]' role='{role}' type='{kind}' />"

    def ref(self, field):
        """'sum:revenue' -> the column-instance name Tableau uses on shelves."""
        agg, name = field.split(":")
        if agg == "none":
            suffix = "ok" if name in self.dimensions else KIND[self.columns[name][0]][2]
        else:
            suffix = "qk"
        return f"[{agg}:{name}:{suffix}]"

    def full(self, field):
        return f"[{self.id}].{self.ref(field)}"

    def instance(self, field):
        agg, name = field.split(":")
        kind = {"nk": "nominal", "ok": "ordinal", "qk": "quantitative"}[self.ref(field)[-3:-1]]
        return f"<column-instance column='[{name}]' derivation='{AGG[agg]}' name='{self.ref(field)}' pivot='key' type='{kind}' />"

    def needed(self, fields):
        names = {f.split(":")[1] for f in fields}
        for name in list(names):
            if name in self.calcs:
                names |= {c for c in self.columns if f"[{c}]" in self.calcs[name][0]}
        return sorted(names)

    def write(self, hyper, path):
        types = {"string": SqlType.text(), "date": SqlType.date(), "integer": SqlType.big_int(), "real": SqlType.double()}
        table = TableDefinition(TableName("Extract", "Extract"), [TableDefinition.Column(n, types[t]) for n, (t, _, _) in self.columns.items()])
        frame = self.frame.copy()
        for n, (t, _, _) in self.columns.items():
            frame[n] = pd.to_datetime(frame[n]).dt.date if t == "date" else frame[n].astype({"string": str, "integer": "int64", "real": float}[t])
        with Connection(hyper.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as con:
            con.catalog.create_schema("Extract")
            con.catalog.create_table(table)
            with Inserter(con, table) as rows:
                rows.add_rows(zip(*(frame[c].tolist() for c in frame)))
                rows.execute()

    def xml(self):
        palette = "".join(f"<encoding attr='color' field='[none:{d}:nk]' type='palette'>" + "".join(f"<map to='{c}'><bucket>&quot;{escape(v)}&quot;</bucket></map>" for v, c in m.items()) + "</encoding>" for d, m in self.colors.items())
        style = f"<style><style-rule element='mark'>{palette}</style-rule></style>" if palette else ""
        return f"""<datasource caption={quoteattr(self.caption)} inline='true' name='{self.id}' version='18.1'>
<connection class='federated'><named-connections><named-connection caption='{self.key}' name='hyper.{self.key}'>
<connection authentication='auth-none' author-locale='en_US' class='hyper' dbname='data/{self.key}.hyper' default-settings='yes' schema='Extract' sslmode='' tablename='Extract' username='tableau_internal_user' />
</named-connection></named-connections>
<relation connection='hyper.{self.key}' name='Extract' table='[Extract].[Extract]' type='table' />
</connection>
<aliases enabled='yes' />
{chr(10).join(self.column(n) for n in [*self.columns, *self.calcs])}
{style}</datasource>"""


class Sheet:
    def __init__(self, name, source, mark, rows, cols, color=None, label=None, sort=None, filters=(), top=None):
        self.name, self.s, self.mark, self.rows, self.cols = name, source, mark, rows, cols
        self.color, self.label, self.sort, self.filters, self.top = color, label, sort, filters, top

    def xml(self):
        s = self.s
        shelf = [*self.rows, *self.cols, *(f for f in (self.color, self.label) if f), *(f"none:{f}" for f in self.filters)]
        if self.sort:
            shelf += [self.sort[1]]
        fields = list(dict.fromkeys(shelf))
        deps = "".join(s.column(n) for n in s.needed(fields)) + "".join(s.instance(f) for f in fields)
        filters = "".join(f"<filter class='categorical' column='{s.full('none:' + f)}' filter-group='{i + 2}'><groupfilter function='level-members' level='{s.ref('none:' + f)}' user:ui-enumeration='all' user:ui-marker='enumerate' /></filter>" for i, f in enumerate(self.filters))
        if self.top:                                  # keep the N rows with the highest value of the sort field
            (row, by), agg = self.sort, "SUM"
            filters += (f"<filter class='categorical' column='{s.full(row)}'><groupfilter count='{self.top}' end='top' function='end' units='records' user:ui-marker='end' user:ui-top-by-field='true'>"
                        f"<groupfilter direction='DESC' expression='{agg}([{by.split(':')[1]}])' function='order' user:ui-marker='order'><groupfilter function='level-members' level='{s.ref(row)}' user:ui-enumeration='all' user:ui-marker='enumerate' /></groupfilter></groupfilter></filter>")
        sort = f"<sort class='computed' column='{s.full(self.sort[0])}' direction='DESC' using='{s.full(self.sort[1])}' />" if self.sort else ""
        sliced = [s.full("none:" + f) for f in self.filters] + ([s.full(self.sort[0])] if self.top else [])
        slices = f"<slices>{''.join(f'<column>{c}</column>' for c in sliced)}</slices>" if sliced else ""
        months = [f for f in self.cols if f.startswith("tmn:")]
        axis = f"<style><style-rule element='axis'><format attr='title' class='0' field='{s.full(months[0])}' scope='cols' value='' /></style-rule></style>" if months else "<style />"
        enc = (f"<color column='{s.full(self.color)}' />" if self.color else "") + (f"<text column='{s.full(self.label)}' />" if self.label else "")
        style = "" if self.color else f"<format attr='mark-color' value='{BLUE}' />"
        join = lambda fs: " / ".join(s.full(f) for f in fs) if len(fs) < 2 else "(" + " / ".join(s.full(f) for f in fs) + ")"
        return f"""<worksheet name={quoteattr(self.name)}>
<layout-options><title><formatted-text><run bold='true' fontsize='12'>{escape(self.name)}</run></formatted-text></title></layout-options>
<table><view><datasources><datasource caption={quoteattr(s.caption)} name='{s.id}' /></datasources>
<datasource-dependencies datasource='{s.id}'>{deps}</datasource-dependencies>{filters}{sort}{slices}<aggregation value='true' /></view>
{axis}
<panes><pane selection-relaxation-option='selection-relaxation-allow'><view><breakdown value='auto' /></view><mark class='{self.mark}' />
<encodings>{enc}</encodings>
<style><style-rule element='mark'><format attr='mark-labels-show' value='{'true' if self.label else 'false'}' /><format attr='mark-labels-cull' value='true' />{style}</style-rule></style></pane></panes>
<rows>{join(self.rows)}</rows><cols>{join(self.cols)}</cols></table></worksheet>"""


CARDS = """<cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' /><card type='marks' /></strip></edge>
<edge name='top'><strip size='2147483647'><card type='columns' /></strip><strip size='2147483647'><card type='rows' /></strip><strip size='31'><card type='title' /></strip></edge></cards>"""


def dashboard(title, sheets, filters):
    """Title, one row of filters, then a two-column grid of sheets. Zone sizes are in 1/100000 of the page."""
    top, bar = 6000, 8000 if filters else 0
    zones, rows = [f"<zone h='{top}' id='3' type-v2='text' w='98000' x='1000' y='1000'><formatted-text><run bold='true' fontsize='18'>{escape(title)}</run></formatted-text></zone>"], (len(sheets) + 1) // 2
    first = sheets[0]
    for i, f in enumerate(filters):
        zones.append(f"<zone h='{bar}' id='{4 + i}' mode='dropdown' name={quoteattr(first.name)} param='{first.s.full('none:' + f)}' type-v2='filter' w='24000' x='{1000 + i * 25000}' y='{1000 + top}' />")
    for sheet in (x for x in sheets if x.color and x.color.startswith("none:")):
        zones.append(f"<zone h='{bar}' id='{10 + sheets.index(sheet)}' name={quoteattr(sheet.name)} param='{sheet.s.full(sheet.color)}' type-v2='color' w='14000' x='{1000 + len(filters) * 25000}' y='{1000 + top}' />")
    start = 1000 + top + bar
    height = (99000 - start) // rows
    for i, sheet in enumerate(sheets):
        zones.append(f"<zone h='{height}' id='{20 + i}' name={quoteattr(sheet.name)} w='49000' x='{1000 + (i % 2) * 49000}' y='{start + (i // 2) * height}'><zone-style><format attr='margin' value='8' /></zone-style></zone>")
    return f"""<dashboard name='Дашборд'><style /><size maxheight='900' maxwidth='1300' minheight='900' minwidth='1300' />
<zones><zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>{''.join(zones)}</zone></zones></dashboard>"""


def build(name, title, sheets, filters=()):
    sources = list(dict.fromkeys(s.s for s in sheets))
    windows = "".join(f"<window class='worksheet' name={quoteattr(s.name)}>{CARDS}</window>" for s in sheets)
    views = "".join(f"<viewpoint name={quoteattr(s.name)}><zoom type='entire-view' /></viewpoint>" for s in sheets)
    xml = f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2024.1.0 (20241.24.0312.0830)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
<preferences><preference name='ui.encoding.shelf.height' value='24' /></preferences>
<datasources>{''.join(s.xml() for s in sources)}</datasources>
<worksheets>{''.join(s.xml() for s in sheets)}</worksheets>
<dashboards>{dashboard(title, sheets, filters)}</dashboards>
<windows source-height='30'><window class='dashboard' maximized='true' name='Дашборд'><viewpoints>{views}</viewpoints><active id='-1' /></window>{windows}</windows>
</workbook>
"""
    folder = ROOT / "Tableau"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.twb").write_text(xml, encoding="utf-8", newline="\n")
    with zipfile.ZipFile(folder / f"{name}.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo(f"{name}.twb", (2026, 1, 1, 0, 0, 0)), xml, zipfile.ZIP_DEFLATED)
        logs = tempfile.gettempdir()          # Hyper writes hyperd.log into the current folder by default
        with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_dir": logs}) as hyper:
            for s in sources:
                path = folder / "data" / f"{s.key}.hyper"
                s.write(hyper, path)
                print(f"Tableau/data/{path.name}: {len(s.frame):,} rows, {path.stat().st_size / 1024:.0f} KB")
        for s in sources:
            z.write(folder / "data" / f"{s.key}.hyper", f"data/{s.key}.hyper")
