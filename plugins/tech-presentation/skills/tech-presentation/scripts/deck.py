#!/usr/bin/env python3
"""JSON からスライド(pptx)を作る build と、pptx の本文・原稿・推定時間を出す inspect。"""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.oxml.ns import qn
    from pptx.util import Inches, Pt
except ImportError:
    sys.exit("python-pptx が必要です: uv run --with python-pptx python deck.py ...")

SLIDE_W, SLIDE_H = 13.333, 7.5  # インチ(16:9)
MARGIN = 0.7
BODY_TOP = 1.75
BODY_W = SLIDE_W - MARGIN * 2
BODY_H = SLIDE_H - BODY_TOP - MARGIN

TEXT = RGBColor(0x00, 0x00, 0x00)
SUB = RGBColor(0x59, 0x59, 0x59)
EMPHASIS = RGBColor(0xFF, 0x00, 0x00)
CODE_BG = RGBColor(0xEE, 0xEE, 0xEE)

MONO_FONT = "Courier New"
# 原稿以外にかかる秒数を inspect が読み戻すための、ノート末尾の目印
EXTRA_RE = re.compile(r"\n?\[extra_seconds: (\d+)\]\s*$")


def width(text):
    """全角を 2 とした表示幅。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WFA" else 1 for c in text)


class Builder:
    def __init__(self, font, base_dir):
        self.prs = Presentation()
        self.prs.slide_width = Inches(SLIDE_W)
        self.prs.slide_height = Inches(SLIDE_H)
        self.font = font
        self.base_dir = base_dir
        self.warnings = []
        self.number = 0

    def warn(self, message):
        self.warnings.append(f"slide {self.number}: {message}")

    def style(self, paragraph, size, color=TEXT, bold=False, font=None):
        for run in paragraph.runs:
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
            run.font.name = font or self.font
            # font.name は欧文だけに効くので、日本語用のフォントも指定する
            rpr = run._r.get_or_add_rPr()
            ea = rpr.find(qn("a:ea"))
            if ea is None:
                ea = rpr.makeelement(qn("a:ea"), {})
                latin = rpr.find(qn("a:latin"))
                latin.addnext(ea)
            ea.set("typeface", self.font)

    def box(self, slide, left, top, w, h, anchor=MSO_ANCHOR.TOP):
        frame = slide.shapes.add_textbox(
            Inches(left), Inches(top), Inches(w), Inches(h)
        ).text_frame
        frame.word_wrap = True
        frame.vertical_anchor = anchor
        return frame

    def text(self, slide, value, left, top, w, h, size, color=TEXT, bold=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        frame = self.box(slide, left, top, w, h, anchor)
        for i, line in enumerate(str(value).split("\n")):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            p.text = line
            p.alignment = align
            self.style(p, size, color, bold)

    def title_shape(self, slide, value, left, top, w, h, size, align, anchor, color=TEXT):
        # タイトルはプレースホルダーに入れる(一覧表示や inspect で見出しになる)
        shape = slide.shapes.title
        shape.left, shape.top = Inches(left), Inches(top)
        shape.width, shape.height = Inches(w), Inches(h)
        frame = shape.text_frame
        frame.word_wrap = True
        frame.vertical_anchor = anchor
        frame.text = value
        for p in frame.paragraphs:
            p.alignment = align
            self.style(p, size, color)

    def bullets(self, slide, items, left, top, w, h):
        flat = []

        def walk(values, level):
            for v in values:
                if isinstance(v, list):
                    walk(v, level + 1)
                else:
                    flat.append((level, str(v)))

        walk(items, 0)
        size = 22
        per_line = int(w * 72 / (size / 2))  # 1 行に入る半角文字数の概算
        lines = sum(1 + width(t) // per_line for _, t in flat)
        if lines > h * 72 / (size * 1.2 + 12):
            self.warn(f"箇条書きが約 {lines} 行あります。分割してください")
        frame = self.box(slide, left, top, w, h)
        for i, (level, value) in enumerate(flat):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            indent = "    " * level
            p.text = f"{indent}- {value}"
            p.space_after = Pt(12)
            self.style(p, size - 4 * min(level, 2), TEXT)

    def code(self, slide, source):
        lines = source.expandtabs(4).rstrip("\n").split("\n")
        longest = max(width(line) for line in lines)
        # 等幅フォントの半角 1 文字は約 0.6em
        size = int(min(24, (BODY_W - 0.4) * 72 / (max(longest, 1) * 0.6),
                       (BODY_H - 0.8) * 72 / (len(lines) * 1.2)))
        if size < 14:
            self.warn(
                f"コードが大きすぎます({len(lines)} 行、最長 {longest} 文字)。抜き出してください"
            )
            size = 14
        shape = slide.shapes.add_shape(
            1, Inches(MARGIN), Inches(BODY_TOP), Inches(BODY_W), Inches(BODY_H - 0.6)
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = CODE_BG
        shape.line.fill.background()
        frame = shape.text_frame
        frame.word_wrap = True
        frame.vertical_anchor = MSO_ANCHOR.TOP
        for i, line in enumerate(lines):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            p.text = line
            p.alignment = PP_ALIGN.LEFT
            self.style(p, size, font=MONO_FONT)

    def table(self, slide, rows):
        cols = max(len(r) for r in rows)
        if len(rows) > 8 or cols > 5:
            self.warn(f"表が大きすぎます({len(rows)} 行 {cols} 列)")
        height = min(BODY_H, 0.6 * len(rows))
        table = slide.shapes.add_table(
            len(rows), cols, Inches(MARGIN), Inches(BODY_TOP), Inches(BODY_W), Inches(height)
        ).table
        for r, row in enumerate(rows):
            for c in range(cols):
                cell = table.cell(r, c)
                cell.text = str(row[c]) if c < len(row) else ""
                for p in cell.text_frame.paragraphs:
                    self.style(p, 20, RGBColor(0xFF, 0xFF, 0xFF) if r == 0 else TEXT, r == 0)

    def image(self, slide, path):
        file = self.base_dir / path
        if not file.is_file():
            raise ValueError(f"画像がありません: {file}")
        picture = slide.shapes.add_picture(str(file), 0, 0)
        scale = min(Inches(BODY_W) / picture.width, Inches(BODY_H - 0.6) / picture.height)
        picture.width = int(picture.width * scale)
        picture.height = int(picture.height * scale)
        picture.left = int((self.prs.slide_width - picture.width) / 2)
        picture.top = Inches(BODY_TOP)

    def extras(self, slide, spec, top):
        """本文の下に、赤字の一文と吹き出しを置く。"""
        if spec.get("emphasis"):
            if width(spec["emphasis"]) > 72:
                self.warn("emphasis が長く、2 行になる可能性があります")
            self.text(slide, spec["emphasis"], MARGIN, top, BODY_W, 0.6, 24, EMPHASIS)
        callouts = spec.get("callouts", [])
        if len(callouts) > 2:
            self.warn("callouts は 2 つまでです。3 つ目以降は省きました")
        for i, value in enumerate(callouts[:2]):
            shape = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGULAR_CALLOUT, Inches(MARGIN + 0.5 + i * 6.2),
                Inches(top + 0.75), Inches(5.0), Inches(0.9)
            )
            shape.fill.solid()
            shape.fill.fore_color.rgb = CODE_BG
            shape.line.color.rgb = SUB
            frame = shape.text_frame
            frame.word_wrap = True
            frame.text = value
            for p in frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER
                self.style(p, 16)
            if width(value) > 70:
                self.warn("吹き出しの文が長すぎます")

    def add(self, spec):
        self.number += 1
        layout = spec.get("layout", "bullets")
        title = spec["title"]
        # 標準テンプレートの 5 番はタイトルのみのレイアウト
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])

        if layout in ("title", "section"):
            size = 48
            if layout == "title":
                self.title_shape(slide, title, MARGIN, 0.8, BODY_W, 3.0, size,
                                 PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
            else:
                self.title_shape(slide, title, MARGIN, 2.2, BODY_W, 3.0, size,
                                 PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, SUB)
            if spec.get("subtitle"):
                self.text(slide, spec["subtitle"], MARGIN, 4.7, BODY_W, 2.2, 28, SUB)
        else:
            if width(title) > 52:
                self.warn("見出しが長く、2 行になる可能性があります")
            self.title_shape(slide, title, MARGIN, 0.4, BODY_W, 1.1, 30,
                             PP_ALIGN.LEFT, MSO_ANCHOR.MIDDLE)
            has_extras = spec.get("emphasis") or spec.get("callouts")
            if has_extras and layout != "bullets":
                self.warn("emphasis と callouts は bullets だけで使えます")
            if layout == "bullets":
                body_h = BODY_H - 2.0 if has_extras else BODY_H
                self.bullets(slide, spec["bullets"], MARGIN, BODY_TOP, BODY_W, body_h)
                self.extras(slide, spec, BODY_TOP + body_h)
            elif layout == "columns":
                col_w = (BODY_W - 0.5) / 2
                for i, key in enumerate(("left", "right")):
                    col = spec[key]
                    x = MARGIN + i * (col_w + 0.5)
                    self.text(slide, col.get("heading", ""), x, BODY_TOP, col_w, 0.6, 24,
                              TEXT, True)
                    self.bullets(slide, col["bullets"], x, BODY_TOP + 0.8, col_w, BODY_H - 0.8)
            elif layout == "code":
                self.code(slide, spec["code"])
            elif layout == "table":
                self.table(slide, spec["rows"])
            elif layout == "image":
                self.image(slide, spec["image"])
            else:
                raise ValueError(f"未知の layout です: {layout}")

            if spec.get("caption"):
                self.text(slide, spec["caption"], MARGIN, SLIDE_H - 0.75, BODY_W, 0.45, 16, SUB)

        notes = spec.get("notes", "")
        if spec.get("extra_seconds"):
            notes = f"{notes}\n[extra_seconds: {int(spec['extra_seconds'])}]"
        if notes:
            slide.notes_slide.notes_text_frame.text = notes


def build(args):
    source = Path(args.spec)
    spec = json.loads(source.read_text(encoding="utf-8"))
    builder = Builder(spec.get("font", "Arial"), source.parent)
    for i, slide in enumerate(spec["slides"], 1):
        try:
            builder.add(slide)
        except KeyError as e:
            sys.exit(f"error: slide {i}: 必須の項目 {e} がありません")
        except ValueError as e:
            sys.exit(f"error: slide {i}: {e}")
    builder.prs.save(args.output)
    for message in builder.warnings:
        print(f"warning: {message}")
    print(f"{args.output}: {builder.number} 枚")


def shape_texts(shapes):
    for shape in shapes:
        if hasattr(shape, "shapes"):  # グループ
            yield from shape_texts(shape.shapes)
        elif shape.has_text_frame:
            if shape.text_frame.text.strip():
                yield shape.text_frame.text
        elif getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                yield " | ".join(cell.text for cell in row.cells)
        else:
            yield f"[テキスト以外の要素: {shape.name}]"


def inspect(args):
    total = 0.0
    without_notes = []
    for number, slide in enumerate(Presentation(args.pptx).slides, 1):
        notes = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.replace("\v", "\n")
        extra = 0
        match = EXTRA_RE.search(notes)
        if match:
            extra = int(match.group(1))
            notes = notes[: match.start()]
        chars = len(re.sub(r"\s", "", notes))
        seconds = chars / args.cpm * 60 + extra
        total += seconds
        if not chars and not extra:
            without_notes.append(number)
        print(f"--- slide {number} (原稿 {chars} 文字, 推定 {seconds:.0f} 秒) ---")
        for value in shape_texts(slide.shapes):
            print(value.replace("\v", "\n"))
        if notes.strip():
            print(f"[原稿]\n{notes.strip()}")

    print(f"\n推定合計: {int(total // 60)} 分 {int(total % 60)} 秒({args.cpm} 文字/分)")
    if without_notes:
        print(f"原稿がなく 0 秒と数えたスライド: {', '.join(map(str, without_notes))}")
    if args.minutes:
        limit = args.minutes * 60
        diff = total - limit
        state = "超過" if diff > 0 else "余り"
        print(f"持ち時間 {args.minutes:g} 分に対して {abs(diff):.0f} 秒の{state}"
              f"(使用率 {total / limit:.0%})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("build", help="JSON から pptx を作る")
    p.add_argument("spec")
    p.add_argument("-o", "--output", required=True)
    p.set_defaults(func=build)

    p = commands.add_parser("inspect", help="pptx の本文・原稿・推定時間を出す")
    p.add_argument("pptx")
    p.add_argument("--minutes", type=float, help="持ち時間(分)")
    p.add_argument("--cpm", type=int, default=300, help="1 分あたりに話す文字数")
    p.set_defaults(func=inspect)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
