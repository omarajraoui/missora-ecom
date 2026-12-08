"""A CV layout chosen in the dashboard, turned into a LaTeX template.

The layout is plain data (photo, columns, color, font, block order), so the
dashboard can edit it visually and the compiler keeps filling the usual
<<placeholders>> with the facts of truth.json. Only known values reach the
LaTeX source: nothing typed by the user is written into it as code.
"""
import math
import re

from src.compiler import _escape_latex

FONTS = {
    "lato": r"\usepackage[default]{lato}",
    "roboto": r"\usepackage[sfdefault]{roboto}",
    "sourcesanspro": r"\usepackage[default]{sourcesanspro}",
    "opensans": r"\usepackage[default]{opensans}",
    "raleway": r"\usepackage[default]{raleway}",
}
BLOCKS = ("summary", "experiences", "education", "skills", "languages")
PHOTO_POSITIONS = ("left", "right", "none")
DEFAULT_LAYOUT = {
    "photo": "left",
    "columns": 1,
    "accent": "#0F766E",
    "font": "lato",
    # One column uses "main" only; two columns put "side" in a narrow left column.
    "main": ["summary", "experiences", "education", "skills", "languages"],
    "side": [],
    "density": "normal",
    "hidden": [],
    "titles": {},
    "photo_size": 2.9,
    "photo_offset": {"x_mm": 0, "y_mm": 0},
    "photo_shape": "round",
    "side_ratio": 32,
    "heading_style": "underline",
    "header_align": "left",
}
DENSITY = {"compact": ("1.2cm", "6pt"), "normal": ("1.5cm", "10pt"), "airy": ("1.8cm", "14pt")}
TITLES = {"summary": "Profil", "experiences": "Expérience professionnelle", "education": "Formation",
          "skills": "Compétences techniques", "languages": "Langues"}
PHOTO_SIZES = {"S": 2.2, "M": 2.9, "L": 3.4}


def photo_center_mm(layout):
    """Center of the fixed photo zone on A4, in mm from its top left."""
    margin = {"compact": 12, "normal": 15, "airy": 18}[layout["density"]]
    x = margin + 22.5
    return (210 - x if layout["photo"] == "right" else x), 32


def _photo_offset(layout, raw):
    raw = raw if isinstance(raw, dict) else {}
    x, y = photo_center_mm(layout)
    radius = layout["photo_size"] * 5
    bounds = {"x_mm": (max(-30, radius - x), min(30, 210 - radius - x)),
              "y_mm": (max(-20, radius - y), min(20, 297 - radius - y))}
    result = {}
    for key, (low, high) in bounds.items():
        value = raw.get(key)
        if not (type(value) is int or (type(value) is float and math.isfinite(value))):
            value = 0
        result[key] = round(max(low, min(high, value)), 2)
    return result


def normalize_layout(raw):
    """Whitelist values and bound free text; invalid values use safe defaults.

    Titles stay plain text in stored JSON so normalization is idempotent. They
    are escaped by _block at the only boundary that writes them into LaTeX.
    """
    raw = raw if isinstance(raw, dict) else {}
    layout = {**DEFAULT_LAYOUT, "main": list(BLOCKS), "side": [], "hidden": [], "titles": {}}
    choices = {"photo": PHOTO_POSITIONS, "font": FONTS, "density": DENSITY,
               "photo_shape": ("round", "square"),
               "heading_style": ("underline", "band", "simple"), "header_align": ("left", "center")}
    for key, allowed in choices.items():
        if isinstance(raw.get(key), str) and raw[key] in allowed:
            layout[key] = raw[key]
    size = raw.get("photo_size")
    if isinstance(size, str):
        size = PHOTO_SIZES.get(size)
    if type(size) is int or (type(size) is float and math.isfinite(size)):
        layout["photo_size"] = round(max(2.0, min(4.0, size)), 1)
    if type(raw.get("columns")) in (int, str) and raw["columns"] in (1, 2, "1", "2"):
        layout["columns"] = int(raw["columns"])
    if isinstance(raw.get("accent"), str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", raw["accent"]):
        layout["accent"] = raw["accent"].upper()
    ratio = raw.get("side_ratio")
    if type(ratio) is int or (type(ratio) is float and math.isfinite(ratio)):
        layout["side_ratio"] = round(max(28, min(40, ratio)), 2)
    main = raw.get("main") if isinstance(raw.get("main"), list) else None
    side = raw.get("side") if isinstance(raw.get("side"), list) else None
    if main is not None or side is not None:
        main = list(dict.fromkeys(b for b in main or [] if isinstance(b, str) and b in BLOCKS))
        side = list(dict.fromkeys(b for b in side or [] if isinstance(b, str) and b in BLOCKS and b not in main))
        main += [b for b in BLOCKS if b not in main and b not in side]
        layout["main"], layout["side"] = main, side
    if layout["columns"] == 1:
        layout["main"], layout["side"] = layout["main"] + layout["side"], []
    if isinstance(raw.get("hidden"), list):
        layout["hidden"] = [b for b in BLOCKS if b != "experiences" and b in raw["hidden"]]
    if isinstance(raw.get("titles"), dict):
        for block in BLOCKS:
            title = raw["titles"].get(block)
            if isinstance(title, str):
                title = "".join(c for c in title if c.isprintable()).strip()[:40]
                if title:
                    layout["titles"][block] = title
    layout["photo_offset"] = _photo_offset(layout, raw.get("photo_offset"))
    return layout


def _block(block, layout):
    if block in layout["hidden"]:
        return ""
    # Angle brackets must not become compiler placeholders after escaping.
    safe_title = _escape_latex(layout["titles"].get(block, TITLES[block]))
    safe_title = safe_title.replace("<", r"\textless{}").replace(">", r"\textgreater{}")
    title = f"\\section{{{safe_title}}}\n"
    if block == "summary":
        return title + "{\\small\\noindent <<summary>>\\par}\n"
    if block in ("experiences", "education"):
        return title + f"\\resumeSubHeadingListStart\n<<{block}>>\n\\resumeSubHeadingListEnd\n"
    return title + f"{{\\small\\raggedright <<{block}>>\\par}}\n"


def _header(layout):
    align = r"\centering " if layout["header_align"] == "center" else r"\raggedright "
    contact = (r"{\small " + align +
               r"\mbox{\faPhone\enspace <<phone>>}\contactsep"
               r"\mbox{\faEnvelope\enspace\href{mailto:<<email>>}{<<email>>}}\contactsep"
               r"\mbox{\faMapMarker*\enspace <<location>>}\par\vspace{1mm}"
               r"\mbox{\faLinkedin\enspace\href{https://<<linkedin>>}{<<linkedin>>}}\par}")
    identity = (r"{\Huge\bfseries <<name>>\par}\vspace{2mm}"
                r"{\large\color{accent} <<title>>\par}\vspace{2mm}" + contact)
    if layout["photo"] == "none":
        return "\\noindent\\begin{minipage}[c]{\\textwidth}\n" + align + identity + "\n\\end{minipage}\n"
    size = layout["photo_size"]
    radius = size / 2
    clip = (f"(0,0) circle ({radius}cm)" if layout["photo_shape"] == "round" else
            f"(-{radius}cm,-{radius}cm) rectangle ({radius}cm,{radius}cm)")
    # The slot stays 45 x 40 mm whatever the image size. The overlay has no
    # bounding box in TeX's flow, so neither text width nor header height changes.
    center_x, center_y = photo_center_mm(layout)
    offset = layout["photo_offset"]
    photo = ("\\begin{minipage}[c][40mm][c]{45mm}\\centering"
             "\\begin{tikzpicture}[remember picture,overlay]"
             f"\\coordinate (cvphotozone) at ([xshift={center_x}mm,yshift=-{center_y}mm]current page.north west);"
             "\\begin{scope}[shift={(cvphotozone)}]"
             f"\\begin{{scope}}[xshift={offset['x_mm']:g}mm,yshift={-offset['y_mm']:g}mm]"
             f"\\clip {clip};"
             f"\\node[inner sep=0pt] at (0,0) {{\\includegraphics[width={size}cm,height={size}cm]{{<<photo_path>>}}}};"
             "\\end{scope}\\end{scope}\\end{tikzpicture}\\end{minipage}")
    text = ("\\begin{minipage}[c]{\\dimexpr\\textwidth-50mm\\relax}" + align +
            identity + "\\end{minipage}")
    return "\\noindent " + (photo + "\\hfill " + text if layout["photo"] == "left" else text + "\\hfill " + photo) + "\n"


def layout_template(raw):
    """The LaTeX template for a layout, with the placeholders compile_cv fills."""
    layout = normalize_layout(raw)
    margin, gap = DENSITY[layout["density"]]
    body = ""
    if layout["columns"] == 2:
        body += f"\\columnratio{{{layout['side_ratio'] / 100:g}}}\n\\begin{{paracol}}{{2}}\n"
        body += "".join(_block(block, layout) for block in layout["side"])
        body += "\\switchcolumn\n" + "".join(_block(block, layout) for block in layout["main"]) + "\\end{paracol}\n"
    else:
        body += "".join(_block(block, layout) for block in layout["main"] + layout["side"])
    heading = {
        "underline": r"\titleformat{\section}{\large\bfseries\color{accent}}{}{0em}{}[\vspace{-2pt}{\color{accent}\titlerule[0.6pt]}]",
        "simple": r"\titleformat{\section}{\large\bfseries\color{accent}}{}{0em}{}",
        "band": r"\titleformat{\section}{\large\bfseries\color{white}}{}{0em}{\cvband}",
    }[layout["heading_style"]]
    return rf"""\documentclass[10pt,a4paper]{{article}}
\usepackage[utf8]{{inputenc}}
\usepackage[T1]{{fontenc}}
{FONTS[layout["font"]]}
\usepackage[french]{{babel}}
\usepackage[left={margin},right={margin},top=1.2cm,bottom=1.2cm]{{geometry}}
\usepackage{{graphicx}}
\usepackage{{tikz}}
\usepackage{{xcolor}}
\usepackage{{fontawesome5}}
\usepackage{{enumitem}}
\usepackage{{titlesec}}
\usepackage{{paracol}}
\usepackage[hidelinks]{{hyperref}}
\definecolor{{accent}}{{HTML}}{{{layout["accent"][1:]}}}
\definecolor{{separator}}{{HTML}}{{B0B0B0}}
\newcommand{{\contactsep}}{{\hspace{{1.5mm}}{{\color{{separator}}\textbar}}\hspace{{1.5mm}}}}
\pagestyle{{empty}}
\setlength{{\parindent}}{{0pt}}
\setlength{{\columnsep}}{{6mm}}
\raggedbottom
\newcommand{{\cvband}}[1]{{\colorbox{{accent}}{{\parbox{{\dimexpr\linewidth-2\fboxsep\relax}}{{\raggedright\strut #1}}}}}}
{heading}
\titlespacing*{{\section}}{{0pt}}{{{gap}}}{{4pt}}
\newcommand{{\resumeItem}}[1]{{\item\small{{{{#1 \vspace{{-2pt}}}}}}}}
% In a narrow column, the dates and place go under the title instead of beside it.
\newcommand{{\resumeSubheading}}[4]{{\vspace{{-2pt}}\item
  \ifdim\linewidth<9cm
  {{\textbf{{#1}}\par\textit{{\small #3}}\par{{\small\color{{black!65}} #2\,\textperiodcentered\, #4}}\par}}\vspace{{2pt}}
  \else
  \begin{{tabular*}}{{\linewidth}}[t]{{@{{}}p{{0.62\linewidth}}@{{\extracolsep{{\fill}}}}r@{{}}}}
  \textbf{{#1}} & \textbf{{\small #2}} \\ \textit{{\small #3}} & \textit{{\small #4}} \\
  \end{{tabular*}}\vspace{{-7pt}}
  \fi}}
\newcommand{{\resumeSubHeadingListStart}}{{\begin{{itemize}}[leftmargin=0pt,label={{}}]}}
\newcommand{{\resumeSubHeadingListEnd}}{{\end{{itemize}}}}
\newcommand{{\resumeItemListStart}}{{\begin{{itemize}}[leftmargin=0.18in,label=\textbullet]}}
\newcommand{{\resumeItemListEnd}}{{\end{{itemize}}\vspace{{-4pt}}}}
\begin{{document}}
{_header(layout)}\par\vspace{{3mm}}
{{\color{{accent}}\hrule height 0.8pt}}
\vspace{{2mm}}
{body}\end{{document}}
"""
