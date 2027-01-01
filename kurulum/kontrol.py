# Python surumu uygun mu? baslat.bat cagirir. 0: uygun, 3: surum uygun degil, 4: 32 bit
import sys
v = sys.version_info[:3]
if v < (3, 9) or v == (3, 9, 7):
    sys.exit(3)
sys.exit(0 if sys.maxsize > 2 ** 32 else 4)
