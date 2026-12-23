// Specialized decoder for the verified OSM planet-dump-ng historical PBF.
typedef unsigned long long U;
typedef long long I;
typedef unsigned char B;
typedef struct {const B *p,*end;} S;
typedef struct {U id,t,v;} Rec;
#define API __declspec(dllexport)
#define HAS(s) ((s).p < (s).end)
#define E ((S){0,0})
static U var(S *s){
 U x=0;int shift=0;
 while(HAS(*s)&&shift<64){unsigned b=*s->p++;x|=(U)(b&127)<<shift;if(!(b&128))break;shift+=7;}
 return x;
}
static I delta(S *s){U n=var(s);return (I)(n>>1)^-(I)(n&1);}
static int field(S *s,S *chunk,U *value){
 U a=var(s),b=var(s);
 *value=b; *chunk=E;
 if((a&7)==2){
  if(b>(U)(s->end-s->p)){s->p=s->end;return -1;}
  chunk->p=s->p;s->p+=b;chunk->end=s->p;
 }else if((a&7)!=0){s->p=s->end;return -1;}
 return (int)(a>>3);
}
static int eq(S s,const char *q){
 while(HAS(s)&&*q)if(*s.p++!=*q++)return 0;
 return !HAS(s)&&!*q;
}
static int invalid(S s){
 return !HAS(s)||eq(s,"no")||eq(s,"construction")||eq(s,"demolished")||eq(s,"razed")||eq(s,"destroyed")||eq(s,"proposed")||eq(s,"removed")||eq(s,"ruins")||eq(s,"planned");
}
API int ways(const B* b,U n,Rec *out,U cap,U *last,B *codes,U nc){
 S blk={b,b+n},g,w,z,d;U a;int m=0;U strings=0,building=0;
 while(HAS(blk)){
  int f=field(&blk,&g,&a);
  if(f==1){
   while(HAS(g)){
    if(field(&g,&z,&a)!=1||strings>=nc)return -1;
    if(eq(z,"building"))building=strings;
    codes[strings++]=invalid(z);
   }
  }else if(f==2){
   while(HAS(g)){
    if(field(&g,&w,&a)!=3)return -2;
    U id=0,ts=0,vis=1;S keys=E,vals=E,info=E,refs=E;
    while(HAS(w)){
     int tag=field(&w,&z,&a);
     if(tag==1)id=a;
     if(tag==2)keys=z;
     if(tag==3)vals=z;
     if(tag==4)info=z;
     if(tag==8)refs=z;
    }
    if(id<last[1])return -3;
    last[1]=id;last[2]++;
    if(!building||id==last[0]||!HAS(refs))continue;
    int good=0;
    while(HAS(keys)){
     U k=var(&keys),v=var(&vals);if(v>=strings)return -4;
     if(k==building&&!codes[v])good=1;
    }
    if(!good)continue;
    while(HAS(info)){
     int tag=field(&info,&d,&a);
     if(tag==2)ts=a;
     if(tag==6)vis=a;
    }
    if(!vis||!ts)continue;
    I first=delta(&refs),ref=first;int cnt=1;
    while(HAS(refs)){ref+=delta(&refs);cnt++;}
    if(cnt<4||ref!=first||first<=0)continue;
    if(m>=cap)return -5;
    out[m++]=(Rec){first,ts,id};last[0]=id;
   }
  }else if(f<0||(f==17&&a!=100)||(f==18&&a!=1000)||((f==19||f==20)&&a))return -6;
 }
 return m;
}
API int nodes(const B* b,U n,Rec *out,U cap){
 S blk={b,b+n},g,w,z,d;U a;int m=0;
 while(HAS(blk)){
  int f=field(&blk,&g,&a);
  if(f==2){
   while(HAS(g)){
    if(field(&g,&w,&a)!=2)return -12;
    S ids=E,times=E,lat=E,lon=E,vis=E;
    while(HAS(w)){
     int tag=field(&w,&z,&a);
     if(tag==1)ids=z;
     if(tag==5)while(HAS(z)){
      int h=field(&z,&d,&a);if(h==2)times=d;if(h==6)vis=d;
     }
     if(tag==8)lat=z;
     if(tag==9)lon=z;
    }
    I id=0,t=0,y=0,x=0;
    while(HAS(ids)){
     if(!HAS(times)||!HAS(lat)||!HAS(lon)||m>=cap)return -13;
     id+=delta(&ids);t+=delta(&times);y+=delta(&lat);x+=delta(&lon);
     int ok=HAS(vis)?var(&vis):1;
     I gx=(x+1800000000LL)/10000,gy=(900000000LL-y)/10000;
     if(gx==360000)gx--;if(gy==180000)gy--;
     U grid=(ok&&gx>=0&&gx<360000&&gy>=0&&gy<180000)?(gy*360000+gx+1):0;
     out[m++]=(Rec){id,t,grid};
    }
   }
  }else if(f<0||(f==17&&a!=100)||(f==18&&a!=1000)||((f==19||f==20)&&a))return -16;
 }
 return m;
}
// Refs sorted by (node_id, way timestamp). Return grid+1 as of creation.
API U match(Rec *r,U nr,Rec *v,U nv,U *grids,Rec *prev){
 U i=0;Rec last=*prev;
 for(U j=0;j<nv;j++){
  Rec curr=v[j];
  while(i<nr&&(r[i].id<curr.id||(r[i].id==curr.id&&r[i].t<curr.t))){
   grids[i]=(r[i].id==last.id&&last.t<=r[i].t)?last.v:0;i++;
  }
  last=curr;
 }
 *prev=last;return i;
}
