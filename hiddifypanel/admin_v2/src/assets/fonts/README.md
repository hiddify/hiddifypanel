TwemojiCountryFlags.woff2: country flags as a font, for systems whose emoji font has none (Windows).
From the country-flag-emoji-polyfill package (MIT), made of Twemoji flag artwork (CC-BY 4.0, Twitter / contributors).

VazirmatnUI-wght.woff2: Vazirmatn[wght].woff2 of the vazirmatn package (SIL OFL 1.1, no reserved font name) with only its
vertical metrics changed, so that a line of Latin text is centred on its letters. The glyphs and the line height
(ascent + descent = 3200 units) are the same: 266 units (0.13em) moved from the descent to the ascent. It is a file and
not `ascent-override` in CSS because Safari does not support that. To rebuild after an update of the package, with
fonttools and brotli:

    from fontTools.ttLib import TTFont
    f = TTFont('node_modules/vazirmatn/fonts/webfonts/Vazirmatn[wght].woff2')
    h, o = f['hhea'], f['OS/2']                 # 2100 / -1100 of 2048 units
    h.ascent = o.sTypoAscender = o.usWinAscent = 2366
    h.descent = o.sTypoDescender = -834
    o.usWinDescent = 834
    f.save('src/assets/fonts/VazirmatnUI-wght.woff2')
