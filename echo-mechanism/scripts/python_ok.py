"""供批处理调用的 Python 版本判定，不输出任何内容。"""

import sys

raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
