import numpy as np,subprocess,json
SR=44100;n=json.load(open('../voice/n2.json'));B,S=n['B'],n['sub'];o=np.zeros(int(45.3*SR));rg=np.random.default_rng(3)
def add(t,x,g):
    i=int(t*SR);x=x[:len(o)-i];o[i:i+len(x)]+=x*g
def wh(d=.42):
    m=int(d*SR);t=np.arange(m)/m;x=rg.normal(size=m);X=np.fft.rfft;y=np.zeros(m);w=1024;h=np.hanning(w)
    for i in range(0,m-w,w//2):
        c=400+3200*np.sin(np.pi*i/m);f=np.fft.rfftfreq(w,1/SR);y[i:i+w]+=np.fft.irfft(X(x[i:i+w]*h)*np.exp(-((f-c)/(c*.5))**2))
    y*=np.sin(np.pi*t)**2;return y/np.abs(y).max()
def pop(f=520):
    t=np.arange(int(.11*SR))/SR;return np.sin(2*np.pi*(f*t+f*3*t*t))*np.exp(-t*38)*np.minimum(1,t*600)
def ding():
    t=np.arange(int(.6*SR))/SR;return (np.sin(2*np.pi*1318*t)+.5*np.sin(2*np.pi*1976*t))*np.exp(-t*8)*np.minimum(1,t*300)/1.5
def shut():
    y=np.zeros(int(.16*SR))
    for s in(0,.075):
        m=int(.03*SR);i=int(s*SR);y[i:i+m]+=rg.normal(size=m)*np.exp(-np.arange(m)/m*6)
    return y/np.abs(y).max()
for i in(1,2,4,6,8,10,11): add(B[i]-.22,wh(),.10 if i!=11 else .05)
for i in(3,5,7,9): add(B[i]-.18,wh(.32),.05)
for t in(S[0][1],S[1][2],S[2][1],S[3][0],S[3][0]+.82,S[3][1],S[4][1],S[5][1],S[6][1],S[6][2],B[7]+.7,S[8][1],S[8][2]): add(t,pop(),.13)
add(B[10]+.7,shut(),.12);add(S[13][1]+.95,ding(),.10)
o.astype(np.float32).tofile('sfx.f32')
