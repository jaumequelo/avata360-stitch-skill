#define NF @N@
#define K 9
__constant float V[NF*10]={@V@};
__constant float R[NF*K*8]={@R@};
__constant float P[NF]={@P@};
__constant float S[NF]={@CS@}; // angulo de la union en cada fotograma
__constant float C[9]={@CAL@};
__constant float U[9]={@CAU@};
#define MODO @MODO@
#define COR @COR@
#define GAN (float4)(@GAN@,1.0f)
const sampler_t sm=CLK_NORMALIZED_COORDS_TRUE|CLK_ADDRESS_CLAMP_TO_EDGE|CLK_FILTER_LINEAR;
float rad(float t,__constant float*C){float q=t*t;return t*(1+q*(C[4]+q*(C[5]+q*(C[6]+q*(C[7]+q*C[8])))));}
float2 lens(float3 d){float th=acos(clamp(-d.x,-1.0f,1.0f));float n=length(d.yz);float2 e=n>1e-6f?d.yz/n:(float2)(0,0);float r=rad(min(th,1.76f),C);return (float2)(-C[0]*r*e.x+C[2],C[1]*r*e.y+C[3])/3840.0f;}
float2 lenu(float3 d){d=normalize(d+cross((float3)(@OM@)*0.01745329f,d));float th=acos(clamp(d.x,-1.0f,1.0f));float n=length(d.yz);float2 e=n>1e-6f?d.yz/n:(float2)(0,0);e+=@FC@f*(1.575f-th)*e.x*(float2)(-e.y,e.x);th+=@DT@f*(th-1.448f)*e.y;{float b=max(th-1.553f,0.0f);th+=0.16f*b*b*e.y;}float r=rad(min(th,1.76f),U);return (float2)(U[0]*r*e.x+U[2],U[1]*r*e.y+U[3])/3840.0f;}
float3 rot(float4 q,float3 v){float3 u=-q.yzw;return v+2.0f*cross(u,cross(u,v)+q.x*v);} // conjugado: mundo->camara
float4 cub(__read_only image2d_t im,float2 q){float2 z=convert_float2(get_image_dim(im));float2 x=q*z-0.5f,f=x-floor(x),b=floor(x)+0.5f;
 float2 w0=f*(-0.5f+f*(1.0f-0.5f*f)),w1=1.0f+f*f*(-2.5f+1.5f*f),w2=f*(0.5f+f*(2.0f-1.5f*f)),w3=f*f*(-0.5f+0.5f*f);
 float2 w12=w1+w2,o=w2/w12;float2 p0=(b-1.0f)/z,p1=(b+o)/z,p2=(b+2.0f)/z;
 return read_imagef(im,sm,p1)*w12.x*w12.y+read_imagef(im,sm,(float2)(p0.x,p1.y))*w0.x*w12.y+read_imagef(im,sm,(float2)(p2.x,p1.y))*w3.x*w12.y+read_imagef(im,sm,(float2)(p1.x,p0.y))*w12.x*w0.y+read_imagef(im,sm,(float2)(p1.x,p2.y))*w12.x*w3.y
 +read_imagef(im,sm,p0)*w0.x*w0.y+read_imagef(im,sm,(float2)(p2.x,p0.y))*w3.x*w0.y+read_imagef(im,sm,(float2)(p0.x,p2.y))*w0.x*w3.y+read_imagef(im,sm,p2)*w3.x*w3.y;}
float4 tomar(__read_only image2d_t s0,__read_only image2d_t s1,__constant float*r,float3 w,float cs){
 float y=0.5f,yu=0.5f; float2 s=(float2)(0.5f,0.5f),su=s; float3 d,du;
 for(int i=0;i<3;i++){float t=clamp(y,0.0f,1.0f)*(K-1);int j=min((int)t,K-2);t-=j;d=rot(normalize(mix(vload4(j,r),vload4(j+1,r),t)),w);s=lens(d);y=s.y;
  t=clamp(yu,0.0f,1.0f)*(K-1);j=min((int)t,K-2);t-=j;du=rot(normalize(mix(vload4(j,r),vload4(j+1,r),t)),w);su=lenu(du);yu=su.y;}
 float th=degrees(acos(clamp(-d.x,-1.0f,1.0f))); float sp=d.z/max(length(d.yz),1e-6f);float co=mix(90.5f,cs,smoothstep(-0.45f,-0.1f,sp)),an=mix(0.8f,@CA@f,smoothstep(-0.45f,-0.1f,sp)); float k=smoothstep(co-an,co+an,th);
 float4 a=k<1?cub(s1,s):(float4)(0),b=k>0?cub(s0,su):(float4)(0); return mix(a,b,k);}
__kernel void view(__write_only image2d_t dst,unsigned int index,__read_only image2d_t a0,__read_only image2d_t a1,__read_only image2d_t b0,__read_only image2d_t b1){
 int2 p=(int2)(get_global_id(0),get_global_id(1)); float2 z=convert_float2(get_image_dim(dst)); int n=min(index,(uint)(NF-1));
 __constant float*m=V+10*n; __constant float*r=R+n*K*8;
 float2 q=((float2)(p.x+0.5f,p.y+0.5f)-z*0.5f)/(z.y*0.5f)*m[9];
 float3 w=normalize((float3)(m[0]*q.x+m[3]*q.y+m[6],m[1]*q.x+m[4]*q.y+m[7],m[2]*q.x+m[5]*q.y+m[8])); float f=P[n];
 float4 c=(float4)(0); if(f<0.98f) c+=(1-f)*tomar(a0,a1,r,w,S[n]); else f=1; if(f>0.02f) c+=f*tomar(b0,b1,r+K*4,w,S[n]); else c/=(1-f);
 write_imagef(dst,p,c);}
