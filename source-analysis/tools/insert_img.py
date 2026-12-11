"""Insert an image reference before the first occurrence of an anchor line in a markdown file.
Usage: python3 insert_img.py FILE 'anchor text' 'images/x.svg' 'alt text' [after]"""
import sys
f, anchor, img, alt = sys.argv[1:5]
after = len(sys.argv) > 5 and sys.argv[5] == "after"
s = open(f, encoding="utf-8").read()
tag = f"![{alt}]({img})"
if tag in s:
    print("already present", img); sys.exit(0)
i = s.index(anchor)
if after:
    j = s.index("\n", i + len(anchor) - 1) + 1
    s = s[:j] + "\n" + tag + "\n" + s[j:]
else:
    s = s[:i] + tag + "\n\n" + s[i:]
open(f, "w", encoding="utf-8").write(s)
print("inserted", img)
