"""Build experimental offline AI bundle from original ai_1. Python 3, no dependencies."""
import struct, pathlib, argparse
def decompress(b):
    out=bytearray(); p=0
    while p<len(b):
        t=b[p]; p+=1; n=t>>4
        if n==15:
            while True:
                x=b[p]; p+=1; n+=x
                if x!=255: break
        out.extend(b[p:p+n]); p+=n
        if p==len(b): break
        d=int.from_bytes(b[p:p+2],'little'); p+=2; n=(t&15)+4
        if (t&15)==15:
            while True:
                x=b[p]; p+=1; n+=x
                if x!=255: break
        for _ in range(n): out.append(out[-d])
    return out
def build(src):
    assert src[:8]==b'UnityFS\0'
    assert struct.unpack_from('>III',src,38)==(65,91,579)
    info=decompress(src[64:129]); data=decompress(src[144:])
    assert len(info)==91 and len(data)==25216
    for name,expected in [(b'DefaultAiConfig',(1,3,1,1,1,1,1,12.0)),(b'AutoPlayLessSmartAiConfig',(0,1,1,1,1,1,1,12.0))]:
        pos=data.index(name); offset=(pos+len(name)+3)&~3
        assert struct.unpack_from('<7if',data,offset)==expected
        struct.pack_into('<7if',data,offset,2,5,1,1,3,0,1,30.0)
    name=b'DefaultAiGameStateScoringValues'
    offset=(data.index(name)+len(name)+3)&~3
    assert struct.unpack_from('<7f',data,offset)==(0,1,0,0.5,0,0,3)
    struct.pack_into('<7f',data,offset,0,1.5,0,0.25,0,0,3)
    # Store the original single block uncompressed, preserving serialized offsets.
    struct.pack_into('>I',info,24,len(data))
    struct.pack_into('>H',info,28,0)
    header=bytearray(src[:64])
    struct.pack_into('>III',header,38,len(info),len(info),576)
    padding=b'\0'*((-len(header)-len(info))%16)
    result=header+info+padding+data
    struct.pack_into('>Q',result,30,len(result))
    assert result[-len(data):]==data
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',default='ai_1')
    p.add_argument('--output',default='ai_1_perfect_v2')
    a=p.parse_args()
    src=pathlib.Path(a.source); dst=pathlib.Path(a.output)
    if src.resolve()==dst.resolve(): raise ValueError('Keep original bundle intact')
    dst.write_bytes(build(src.read_bytes()))
    print('Created',dst)
