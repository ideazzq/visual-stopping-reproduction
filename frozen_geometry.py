"""Paper-faithful spatial gate from EAGLE final Eq. 3--4,6--8.

Only geometry is implemented here. Semantic claim comparison must be supplied
by the declared judge; this module does not substitute answer equality for it.
All boxes use original-image pixel [x1,y1,x2,y2] coordinates.
"""
from itertools import combinations

def iou(a,b):
    if len(a)!=4 or len(b)!=4:raise ValueError('box must contain four coordinates')
    if a[2]<=a[0] or a[3]<=a[1] or b[2]<=b[0] or b[3]<=b[1]:return 0.0
    overlap=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return overlap/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-overlap)

def spatial_alignment(a,b,threshold=.4):
    if not a or not b:return False
    return all(max(iou(x,y) for y in b)>threshold for x in a) and all(max(iou(y,x) for x in a)>threshold for y in b)

def early_exit(answers,boxsets,claim_pair_compatible,threshold=.4):
    """Answers must already be semantically normalized by the declared judge."""
    if not answers or len(answers)!=len(boxsets):raise ValueError('nonempty matched agents required')
    if len(set(answers))!=1:return False
    return all(spatial_alignment(boxsets[i],boxsets[j],threshold) and claim_pair_compatible[(i,j)] for i,j in combinations(range(len(answers)),2))

def analytical_controls():
    a=[0,0,10,10];b=[20,0,30,10];c=[40,0,50,10]
    # Same sufficient witness: aligned; two alternative witnesses: unaligned.
    assert spatial_alignment([a],[a])
    assert not spatial_alignment([a],[b])
    # A shared anchor does NOT make extra, unmatched witnesses aligned.
    assert not spatial_alignment([c,a],[c,b])
    assert not spatial_alignment([],[])
    assert early_exit(['yes','yes'],[[a],[a]],{(0,1):True})
    assert not early_exit(['yes','yes'],[[a],[a]],{(0,1):False})
    assert not early_exit(['yes','yes'],[[a],[b]],{(0,1):True})
    return {'spatial_and_semantic_controls':'passed', 'model_calls':0,
            'scope':'Geometric formula checks, not evidence of naturally occurring model failures.'}

if __name__=='__main__':
    import json
    print(json.dumps(analytical_controls()))
