# Unicode classes (watermark pass)

Taxonomy follows Layer A of [watermarks-remover](https://github.com/guillaumemeyer/watermarks-remover): deterministic character-level scrubbing. This skill does **not** implement Layer B (statistical rewrite).

| Category | Examples | Default |
| --- | --- | --- |
| Zero-width | ZWSP `U+200B`, Word Joiner `U+2060`, stray BOM `U+FEFF`, soft hyphen `U+00AD`, Mongolian vowel separator `U+180E`, combining grapheme joiner `U+034F` | always stripped |
| Bidi controls | RLO/LRO overrides, embedding and isolate marks | always stripped |
| Unicode Tag block | `U+E0000`-`U+E007F` (can hide an entire invisible ASCII payload, one tag char per byte) | always stripped, no exception |
| Variation selectors | `U+FE00`-`U+FE0F` plus supplement | stripped, **except** VS15/16 directly adjacent to an emoji |
| ZWJ / ZWNJ | `U+200D` / `U+200C` | stripped, **except** adjacent to an emoji |
| Exotic spaces | NBSP, en/em spaces, ideographic space, and similar | normalized to a plain ASCII space, not deleted |

There is no legitimate authorial reason for a bidi override or a Tag-block character in prose. Those are safe to auto-strip.

Emoji-glue (ZWJ / VS16 next to a real emoji) is preserved unless `--strip-emoji-glue`. Only use that flag when the corpus should contain no emoji at all.
