"""Pure data tests. An additional test in the editor reads actual placed actors."""
import unittest,tempfile,json
from pathlib import Path
from install_offsets import apply_folder, ALLOWED
from offsets import baseline,build

def sample(era):
    return [(i,tuple(x),(0,0,0),(1,1,1),name) for i,(x,name) in baseline(era).items()]
def change(row,v):
    i,c,r,s,m=row
    return i,[p+q for p,q in zip(c,v)],r,s,m

class RoundTrip(unittest.TestCase):
    def test_base(self):
        for e in ('old','modern'):self.assertEqual(build(e,sample(e)),{'version':1,'objects':[]})
    def test_world_units_and_merge(self):
        states=sample('modern')
        states[0]=change(states[0],(100,-250,75))
        p=build('modern',states)
        self.assertEqual(p['objects'][0],dict(era=1,id=states[0][0],offset=[1,2.5,.75]))
        east=sample('old');east[4]=change(east[4],(-800,800,800))
        q=build('old',east,p)
        self.assertEqual(q['objects'][0],dict(era=0,id=east[4][0],offset=[-8,-8,8]))
        self.assertEqual(q['objects'][1],p['objects'][0])
        self.assertEqual(build('old',sample('old'),q),p)
    def test_invalid(self):
        states=sample('modern')
        i,p,r,s,m=states[0]
        tests=[states[:-1],states+[states[1]],[(0,p,r,s,m)],[(i,p,(0,.1,0),s,m)],[(i,p,r,(1,1,1.01),m)],[(i,p,r,s,'Other')],[change(states[0],(0,-801.,0))],[change(states[0],(0,float('nan'),0))]]
        for wrong in tests:
            with self.assertRaises(ValueError):build('modern',wrong+states[1:] if len(wrong)==1 else wrong)
        for previous in ({},dict(version=1,objects=[dict(era=0,id=-1,offset=[0]*3)]),dict(version=1,objects=[dict(era=1,id=i,offset=[0]*3)]*2)):
            with self.assertRaises(ValueError):build('modern',states,previous)
    def test_safe_install_and_undo(self):
        root=Path(__file__).resolve().parents[1]/'Records'
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            t=Path(tmp);content=t/'game';output=t/'export'
            output.mkdir();content.mkdir()
            (content/'WorkshopAllowed.json').write_text(json.dumps(ALLOWED))
            before=b'{"version":1,"objects":[]}\n'
            dest=content/'Workshop.json';dest.write_bytes(before)
            e=sample('old');e[3]=change(e[3],(0,13,0))
            delta=output/'Workshop.json'
            delta.write_text(json.dumps(build('old',e)))
            self.assertTrue(apply_folder(content,output)['changed'])
            self.assertEqual(dest.read_bytes(),delta.read_bytes())
            self.assertFalse(apply_folder(content,output)['changed'])
            self.assertTrue(apply_folder(content,output,True)['changed'])
            self.assertEqual(dest.read_bytes(),before)
            delta.write_text('{"version":1,"objects":[{"id":-1,"era":1,"offset":[1,2,3]}]}')
            with self.assertRaises(ValueError):apply_folder(content,output)
            self.assertEqual(dest.read_bytes(),before)
            dest.write_bytes(before+b'\n')
            with self.assertRaises(ValueError):apply_folder(content,output,True)
if __name__=='__main__':unittest.main()
