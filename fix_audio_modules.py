#!/usr/bin/env python3
"""Keep the shared audio helpers built-in so the two sound cards can be modules."""
import re
from pathlib import Path

base = Path("drivers/unisoc_platform/audio/sprd")

# 1. Makefile: build sprd-asoc-common.o into the kernel, not into the card module
mk = base / "Makefile"
text = mk.read_text()
new = re.sub(r"(snd-soc-sprd-card-objs\s*:=\s*)sprd-asoc-common\.o\s+", r"\1", text)
if new == text:
    raise SystemExit("[ERROR] Makefile: card object list not found")
new += "\n# Shared helpers used by built-in audio drivers\nobj-$(CONFIG_SND_SOC_UNISOC) += sprd-asoc-common.o\n"
mk.write_text(new)

# 2. Move the DFM data and its getter out of the card driver
card = base / "vbc-rxpx-codec-sc27xx.c"
text = card.read_text()
text, n1 = re.subn(r"static struct sprd_dfm_priv priv_dfm;\s*struct sprd_dfm_priv dfm_priv_get\(void\)\s*\{[^}]*\}\s*EXPORT_SYMBOL\(dfm_priv_get\);\n", "", text)
text, n2 = re.subn(r"priv_dfm = dfm;", "dfm_priv_set(&dfm);", text)
if n1 != 1 or n2 != 1:
    raise SystemExit("[ERROR] card driver: DFM code not found")
card.write_text(text)

hdr = base / "include/dfm.h"
text = hdr.read_text()
decl = "struct sprd_dfm_priv dfm_priv_get(void);"
if decl not in text:
    raise SystemExit("[ERROR] dfm.h: declaration not found")
hdr.write_text(text.replace(decl, decl + "\nvoid dfm_priv_set(const struct sprd_dfm_priv *dfm);"))

# 3. Export every non-static function of the helpers for the modules
common = base / "sprd-asoc-common.c"
text = common.read_text()
names = re.findall(r"^(?!static)(?:inline )?(?:int|void|struct regmap \*)\s*\*?(\w+)\([^;{]*\)\s*\{", text, re.M)
exports = [f"EXPORT_SYMBOL({n});" for n in names if f"EXPORT_SYMBOL({n})" not in text and f"EXPORT_SYMBOL_GPL({n})" not in text]
text += '''
#include "dfm.h"

static struct sprd_dfm_priv priv_dfm;

void dfm_priv_set(const struct sprd_dfm_priv *dfm)
{
	priv_dfm = *dfm;
}
EXPORT_SYMBOL(dfm_priv_set);

struct sprd_dfm_priv dfm_priv_get(void)
{
	return priv_dfm;
}
EXPORT_SYMBOL(dfm_priv_get);
''' + "\n".join(exports) + "\n"
common.write_text(text)
print(f"[INFO] Audio patch applied, {len(exports)} symbols exported")
