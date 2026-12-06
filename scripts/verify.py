"""Save actual unittest output; preserve the exit status for CI or presentation."""
from pathlib import Path
import subprocess
import sys


def main():
    result = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                            text=True, encoding='utf-8', stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    Path('docs').mkdir(exist_ok=True)
    Path('docs/test-results.txt').write_text(result.stdout, encoding='utf-8')
    print(result.stdout)
    raise SystemExit(result.returncode)


if __name__ == '__main__':main()
