"""Instructions by part of the program and by function, counted exactly.

valgrind --tool=callgrind --callgrind-out-file=cg.out leanox check -j 1 FILE
callgrind_annotate --auto=no --threshold=100 cg.out | python3 -I tools/callgrind_sum.py

Linux only, and about 40 times slower than a plain run."""
import re,sys,collections
F=collections.Counter(); T=0
for l in sys.stdin:
    m=re.match(r'\s*([\d,]+) \(\s*[\d.]+%\)\s+(.*)$',l)
    if not m: continue
    n=int(m[1].replace(',',''))
    if 'PROGRAM TOTALS' in m[2]: T=n; continue
    s=re.sub(r'\s+\[.*$','',m[2]); f=s.split(':',1)[1] if ':' in s else s
    F[re.sub(r"_\d+_\d+_code|'\d+|\.\w+$",'',f).replace('camlLeanox__','').replace('camlLeanox_core__','')]+=n
print('total %.2f G, listed %.2f G'%(T/1e9,sum(F.values())/1e9))
A=collections.Counter()
for f,n in F.items(): A[f.split('__')[0] if '__' in f and f[0].isupper() else 'runtime and C']+=n
for a,n in A.most_common(12): print('  %-16s %6.2f G %5.1f%%'%(a,n/1e9,100*n/T))
for f,n in F.most_common(60): print('%6.2f G %5.1f%%  %s'%(n/1e9,100*n/T,f[:70]))
