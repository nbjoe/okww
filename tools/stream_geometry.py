"""Map half-open desktop client rectangles through a centered, aspect-fit stream."""
from dataclasses import dataclass


@dataclass(frozen=True)
class View:
    display: tuple
    stream: tuple
    client: tuple

    def __post_init__(self):
        if any(n<=0 for n in (*self.display,*self.stream)):
            raise ValueError('invalid dimensions')
        x,y,x2,y2=self.client
        if not (0<=x<x2<=self.display[0] and 0<=y<y2<=self.display[1]):
            raise ValueError('client must fit on screen')
        l,t,r,b=self.bounds
        if r<=l or b<=t:
            raise ValueError('empty stream crop')

    @property
    def bounds(self):
        w,h=self.display
        sw,sh=self.stream
        k=min(sw/w,sh/h)
        x,y,r,b=self.client
        return (round((sw-w*k)/2+x*k),round((sh-h*k)/2+y*k),
                round((sw-w*k)/2+r*k),round((sh-h*k)/2+b*k))

    def crop(self,frame):
        if frame.shape[:2]!=self.stream[::-1]:
            raise ValueError('unexpected video dimensions')
        l,t,r,b=self.bounds
        return frame[t:b,l:r]

    def to_stream(self,x,y):
        x1,y1,x2,y2=self.client
        if not (0<=x<x2-x1 and 0<=y<y2-y1):
            raise ValueError('point outside client')
        l,t,r,b=self.bounds
        return l+int((x+.5)*(r-l)/(x2-x1)),t+int((y+.5)*(b-t)/(y2-y1))
