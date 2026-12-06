"""Execute the same unittest contract against the baseline and final code."""
import os
from pathlib import Path
import subprocess
import sys


def main():
    summary = {}
    for label, baseline in [('before', True), ('after', False)]:
        env = os.environ.copy()
        if baseline:env['COMPARISON_BASELINE']='1'
        else:env.pop('COMPARISON_BASELINE', None)
        result = subprocess.run([sys.executable, '-m', 'unittest', 'tests.test_contract', '-v'], env=env,
                                text=True, encoding='utf-8', stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        Path(f'docs/comparison-{label}-tests.txt').write_text(result.stdout,encoding='utf-8')
        summary[label] = {'exit_code':result.returncode,'output':f'comparison-{label}-tests.txt'}
        print(f'{label.upper()}: exit {result.returncode}')
        print(result.stdout)
    if summary['after']['exit_code'] != 0:raise SystemExit(1)


if __name__ == '__main__':main()
