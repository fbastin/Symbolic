import sys, warnings, multiprocessing as mp
warnings.simplefilter("ignore")
sys.path.insert(0, '.')
def summ(q):
    from symbolic.engine import answer
    o = answer(q, 'en')
    if o.get('error'): return 'ERR ' + o['error'][:60]
    ps = [p for p in o['pods'] if p['title'] != 'Input interpretation']
    return ' || '.join(f"{p['title']}: {(p['items'][0].get('text','') if p['items'] else '')[:50]}" for p in ps[:2])
def one(pair):
    a, b = pair
    return a, b, summ(a), summ(b)
if __name__ == '__main__':
    pairs = [l.rstrip('\n').split('\t') for l in open(sys.argv[1]) if l.strip()]
    with mp.get_context('fork').Pool(4) as p:
        for a, b, sa, sb in p.map(one, pairs):
            print(('SAME' if sa == sb else 'DIFF'), '|', a, '→', b); 
            if sa != sb: print('   old:', sa); print('   new:', sb)
