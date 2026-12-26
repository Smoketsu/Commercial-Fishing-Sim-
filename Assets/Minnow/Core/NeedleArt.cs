using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Needle Sound. World dimensions are metres. Y points up.
    public sealed class NeedleArt
    {
        public const string Lamp="FFD588"; // Emissive colour, hexadecimal sRGB.
        const string Rock="Basalt"; // Fresh basalt material key.
        const string Ash="Dolerite"; // Weathered basalt material key.
        const string Tide="Brine"; // Wet rock material key.
        const string Birds="Rookery"; // Stained nesting rock material key.
        const string Grass="Turf"; // Maritime grass material key.
        const string Lip="Heather"; // Dry turf material key.
        const string Chalk="Chalk"; // Bird deposit material key.
        const string Red="Oxide"; // Red siding material key.
        const string Roof="Zinc"; // Roofing material key.
        const string Wood="Oak"; // Timber material key.
        const string Pile="Creosote"; // Treated timber material key.
        const string White="Limewash"; // Painted masonry material key.
        const string Steel="Iron"; // Weathered metal material key.
        const string Pane="Glass"; // Unlit glass material key.
        const string Rubber="Rubber"; // Fender material key.
        const string Gear="Marine"; // Fishing equipment material key.
        const string Orange="Buoy"; // Float material key.
        const string Rope="Hemp"; // Rope material key.
        const string Brown="Tuff"; // Olive brown volcanic rock material key.
        const string Rust="Scoria"; // Iron-bearing tuff material key.
        const string Salt="Shell"; // Encrusted rock material key.
        const string Green="GreenRoof"; // Green roofing material key.
        const string Tile="RedRoof"; // Red roofing material key.
        const string Joint="Joint"; // Recessed fracture material key.
        const string Old="OldOxide"; // Faded siding material key.
        const string Breccia="Breccia"; // Mixed volcanic rock material key.
        const string Ochre="Ochre"; // Fresh volcanic rock material key.
        const string Moss="LedgeMoss"; // Damp moss material key.
        const string Ravine="Ravine"; // Shaded tuff material key.
        const string CaveRock="Cave"; // Unlit cave interior material key.
        const string Feather="Gannet"; // Pale plumage material key.
        const string Wing="FlightFeather"; // Dark primary feather material key.

        public static readonly string[] Surfaces={
            Rock,Ash,Tide,Birds,Grass,Lip,Red,Roof,Wood,Pile,White,Steel,
            Pane,Rubber,Gear,Orange,Rope,Chalk,Brown,Rust,Salt,Green,Tile,
            Joint,Old,Breccia,Ochre,Moss,Ravine,CaveRock,Feather,Wing
        }; // Non-emissive material keys in texture generation order.

        static readonly V X=V.UnitX; // East unit vector.
        static readonly V Y=V.UnitY; // Up unit vector.
        static readonly V Z=V.UnitZ; // North unit vector.
        const float Turn=2*PI; // Full revolution, radians.
        public const float Deck=.6f; // Pier elevation, m.
        const float LightE=99; // Lighthouse easting, chart m.
        const float LightN=299; // Lighthouse northing, chart m.
        const float Plinth=11.35f; // Lighthouse footing elevation, m.
        const float Cell=136; // Horizontal mesh bucket width, m.
        const float Bed=-40f; // Submerged termination, m. Deep enough that the clear water hides where the rock ends.
        const float Shoulder=38; // Coastal profile guide distance, m.
        const float Reach=308; // Mainland profile coordinate limit, m.
        const int Target=392000; // Desired complete triangle count.
        const int Spent=252935; // Triangle count that the harbour columns were fitted to.
        const int Full=437600; // Total that loose rocks may fill, triangles.
        const int Limit=439200; // Detail allocation ceiling, triangles.
        const int BirdLimit=400; // Maximum individual birds.
        const int StackLimit=6990; // Triangle allowance per needle.
        const int Bands=2; // Grass slope intervals above each warm rock edge.
        int heapReserve=TuffHeapReserve(); // Additional exposed heap geometry still reserved, triangles.

        // Result is the extra cost of the eight wider block deposits, triangles.
        static int TuffHeapReserve()
        {
            int total=0; // Uncommitted heap allowance, triangles.
            for(int i=0;i<8;i++) // i is an island deposit index.
            {
                int seed=7100000+i*2711; // Original site variation identifier.
                int previous=31+(int)(10*H(seed,3822)); // Previous block count.
                total+=30*16+8-previous*8;
            }
            return total;
        }

        // p is the horizontal block centre, m. t,f are orthogonal horizontal unit axes.
        // size is the long half-width, m. crest is the desired highest elevation, m.
        // support is the underlying deposit elevation, m. seed selects block variation.
        // mat is the mineral key. wet selects a partly submerged block.
        // wash gives the wet band's top at a point, m, or null for a block without a band.
        // Result indicates successful placement within the charted shore.
        bool TuffBlock(V p,V t,V f,float size,float crest,float support,
                       int seed,string mat,bool wet,System.Func<V,float> wash=null)
        {
            float yaw=.62f*R(seed,4100); // Plan rotation, radians.
            float tilt=(5+34*H(seed,4101))*PI/180; // Resting inclination, radians.
            float sign=R(seed,4102)<0?-1:1; // Direction of inclination.
            V a=Unit(t*Cos(yaw)+f*Sin(yaw),X); // Long horizontal block axis.
            V b=Unit(f*Cos(yaw)-t*Sin(yaw),Z); // Short horizontal block axis.
            V across=b*Cos(tilt)+Y*(sign*Sin(tilt)); // Tilted short axis.
            V up=Y*Cos(tilt)-b*(sign*Sin(tilt)); // Tilted thickness axis.
            float w=size; // Long half-width, m.
            float d=size*(.63f+.25f*H(seed,4103)); // Short half-width, m.
            float h=size*(.46f+.19f*H(seed,4104)); // Half-thickness, m.
            float cut=.29f+.32f*H(seed,4105); // Missing corner fraction.
            float skew=.055f+.095f*H(seed,4106); // Fracture shear fraction.
            float shear=skew*(H(seed,4107)<.5f?-1:1); // Signed plan shear.
            float lean=.053f+.084f*H(seed,4108); // Upper face skew fraction.
            float taper=.82f+.115f*H(seed,4109); // Upper footprint fraction.
            float mirror=H(seed,4110)<.5f?-1:1; // Clipped corner orientation.
            float[] x={-1,1,1,1-cut,-1}; // Long-axis corner coordinates, fractions.
            float[] z={-1,-1,1-cut,1,1}; // Short-axis corner coordinates, fractions.
            var bottom=new V[5]; // Lower polygon offsets, m.
            var top=new V[5]; // Upper polygon offsets, m.
            float low=float.MaxValue,high=float.MinValue; // Vertical block limits, m.
            float radius=0; // Maximum horizontal corner radius, m.

            for(int i=0;i<5;i++) // i is a clipped box corner.
            {
                float u=x[i]*mirror; // Local longitudinal coordinate.
                float v=z[i]; // Local transverse coordinate.
                float jitter=.052f+.064f*H(seed,i+4111); // Corner displacement fraction.
                float px=u+shear*v+jitter*R(seed,i+4120); // Broken plan coordinate.
                float pz=v+.078f*u+jitter*.71f*R(seed,i+4130); // Broken cross coordinate.
                float qx=px*taper+lean*R(seed,4140)+
                         .057f*R(seed,i+4141); // Upper longitudinal coordinate.
                float qz=pz*taper+.079f*R(seed,4150)+
                         .049f*R(seed,i+4151); // Upper transverse coordinate.
                float baseH=-h*(1+.081f*R(seed,i+4160)); // Lower corner elevation, m.
                float topH=h*(1+.14f*R(seed,i+4170)); // Upper corner elevation, m.
                bottom[i]=a*(w*px)+across*(d*pz)+up*baseH;
                top[i]=a*(w*qx)+across*(d*qz)+up*topH;
                low=Min(low,Min(bottom[i].Y,top[i].Y));
                high=Max(high,Max(bottom[i].Y,top[i].Y));
                radius=Max(radius,Max(Flat(bottom[i]).Length(),Flat(top[i]).Length()));
            }

            float span=Max(.001f,high-low); // Original vertical extent, m.
            float squash=Min(1,1.075f*radius/span); // Maximum permitted height fraction.
            float height=span*squash; // Actual complete block height, m.
            float cap=wet?Min(crest,height*(.55f+.19f*H(seed,4180))):
                      Min(crest,support+height*.82f); // Supported top elevation, m.
            float excess=Outside(p)+radius; // Circumscribed reach beyond land, m.
            if(excess>-.012f)p-=f*(excess+.012f);
            if(Outside(p)+radius>.019f)return false;
            p.Y=cap-high*squash;
            V inside=V.Zero; // Interior reference point, m.
            for(int i=0;i<5;i++) // i is a transformed block corner.
            {
                bottom[i].Y*=squash;
                top[i].Y*=squash;
                bottom[i]+=p;
                top[i]+=p;
                inside+=bottom[i]+top[i];
            }
            inside*=.1f;

            // l,r,u are ordered angular block corners, m.
            void Face(V l,V r,V u)
            {
                V outward=(l+r+u)/3-inside; // Visible face direction.
                Washed(mat,l,r,u,outward,wash);
            }

            for(int i=0;i<5;i++) // i is a fractured side.
            {
                int j=(i+1)%5; // Wrapped next corner index.
                V l=bottom[i],r=bottom[j],u=top[i],v=top[j]; // Side corners, m.
                if(Diagonal(l,r,v,u))
                {
                    Face(l,r,v);
                    Face(l,v,u);
                }
                else
                {
                    Face(l,r,u);
                    Face(r,v,u);
                }
            }
            for(int i=1;i<4;i++) // i is a cap fan interval.
            {
                Face(top[0],top[i],top[i+1]);
                Face(bottom[0],bottom[i+1],bottom[i]);
            }
            return true;
        }

        // q is the island shore chainage, m. loop is the perimeter, m.
        // Result is the periodic coverage of comparatively dry shoreline.
        static float TuffDry(float q,float loop)
        {
            float sum=0,weight=0; // Weighted dry coverage and total weight.
            for(int i=-5;i<=5;i++) // i is a neighbouring exposure sample.
            {
                float d=i*.56f; // Alongshore sampling offset, m.
                float x=q+d; // Wrapped sample chainage, m.
                if(x<0)x+=loop;
                if(x>=loop)x-=loop;
                float a=Field(x/6.3f,2669); // Original exposure field.
                float b=Field((x-loop)/6.3f,2669); // Wrapped exposure field.
                float value=Mix(a,b,Ease(loop-96,loop-12,x)); // Periodic shoreline exposure.
                float w=1-.46f*Abs(i)/5; // Smoothing weight.
                sum+=w*Ease(.125f,.295f,value);
                weight+=w;
            }
            return Sat(sum/weight);
        }

        // s is a shared island beach profile.
        // Preserve the rock root while ordering the fan elevations from sea to land.
        static void TuffBeachGrade(Station s)
        {
            if(!s.Island || s.Beach==null || s.Beach.Length<2)return;
            int last=s.Beach.Length-1; // Final ground sample index.
            V guide=Unit(s.In,-Z); // Landward profile direction.
            float run=V.Dot(Flat(s.Foot-s.Toe),guide); // Available dry beach run, m.
            if(run<=.0001f)return;
            float rise=Min(.32f,.075f*run); // Minimum uninterrupted ascent, m.
            float toeY=Min(s.Toe.Y,s.Foot.Y-rise); // Ordered upper wet elevation, m.
            s.Toe.Y=toeY;
            s.Beach[0]=s.Toe;
            s.Beach[last]=s.Foot;
            float previous=toeY; // Previous ground elevation, m.
            float remaining=s.Foot.Y-toeY; // Total dry beach rise, m.
            float gap=Min(.028f,.32f*remaining/last); // Minimum row ascent, m.
            for(int i=1;i<last;i++) // i is an interior ground sample.
            {
                V p=s.Beach[i]; // Current beach corner, m.
                float lower=previous+gap; // Minimum permitted elevation, m.
                float upper=s.Foot.Y-gap*(last-i); // Maximum permitted elevation, m.
                p.Y=Max(lower,Min(upper,p.Y));
                s.Beach[i]=p;
                previous=p.Y;
            }
            s.Apron=s.Beach[last/2];
        }

        // a,b,c are ordered island shore triangle corners, m.
        // Result indicates an outward, upward or vertical visible shoreline face.
        static bool TuffShoreFacing(V a,V b,V c)
        {
            V cross=V.Cross(b-a,c-a); // Oriented double area, square m.
            V outward=Unit(Flat((a+b+c)/3-Summit),Z); // Local radial seaward direction.
            return cross.LengthSquared()>1e-12f &&
                   V.Dot(cross,outward)>-.00001f && cross.Y>=-.00001f;
        }

        int washSplits; // Triangles added by Washed, which the talus allowances leave out.

        // s is a material key. a,b,c are corners, m. f faces out.
        // wash gives the wet band's top at a point, m, or null for one material throughout.
        // Draws a face with its part below the band's top in wet rock, cutting it where it crosses.
        void Washed(string s,V a,V b,V c,V f,System.Func<V,float> wash)
        {
            if(wash==null){Tri(s,a,b,c,f);return;}
            float x=a.Y-wash(a),y=b.Y-wash(b),z=c.Y-wash(c); // Corner heights above the band, m.
            bool up=x>0,vp=y>0,wp=z>0; // Dry corner flags.
            if(up==vp && vp==wp){Tri(up?s:Tide,a,b,c,f);return;}
            if(vp!=up && vp!=wp){(a,b,c)=(b,c,a);(x,y,z)=(y,z,x);up=vp;} // Bring the corner that is alone on its side to a.
            else if(wp!=up && wp!=vp){(a,b,c)=(c,a,b);(x,y,z)=(z,x,y);up=wp;}
            V l=V.Lerp(a,b,x/(x-y)),r=V.Lerp(a,c,x/(x-z)); // Where the band's top crosses the two sides from a, m.
            int before=triangles; // Triangle count before this face.
            Tri(up?s:Tide,a,l,r,f);
            Q(up?Tide:s,l,b,c,r,f);
            washSplits+=triangles-before-1; // Empty triangles are left out, as where a corner lies on the band's top.
        }

        // edge is the deposit origin, m. t,f are shore tangent and seaward units.
        // half is the deposit half-width, m. run is the available inland distance, m.
        // grade is the resting gradient, m/m. wash gives the wet band's top at a point, m.
        void TuffCore(V edge,V t,V f,float half,float run,float grade,System.Func<V,float> wash)
        {
            float front=.075f; // Buried seaward margin, m.
            float bottom=-.24f; // Buried deposit base elevation, m.
            float height=Max(.08f,grade*(run-front)-.255f); // Supporting ridge elevation, m.
            float crown=Max(.17f,half-run); // Upper ridge half-width, m.
            V a=edge-t*half-f*front+Y*bottom; // Left submerged toe, m.
            V b=edge+t*half-f*front+Y*bottom; // Right submerged toe, m.
            V c=edge+t*half-f*run+Y*bottom; // Right buried rear, m.
            V d=edge-t*half-f*run+Y*bottom; // Left buried rear, m.
            V l=edge-t*crown-f*run+Y*height; // Left supporting ridge, m.
            V r=edge+t*crown-f*run+Y*height; // Right supporting ridge, m.
            if(Outside(a)>.015f || Outside(b)>.015f ||
               Outside(c)>.015f || Outside(d)>.015f ||
               Outside(l)>.015f || Outside(r)>.015f)return;
            const int strips=6; // Front strips, so that the band's edge can wander.
            for(int i=0;i<strips;i++) // i is a front strip.
            {
                float u=i/(float)strips,v=(i+1f)/strips; // Strip sides, fractions.
                V p=V.Lerp(a,b,u),q=V.Lerp(a,b,v); // Strip toes, m.
                V x=V.Lerp(l,r,u),y=V.Lerp(l,r,v); // Strip ridges, m.
                Washed(Ravine,p,q,y,Y,wash);
                Washed(Brown,p,y,x,Y,wash);
            }
            washSplits+=2*strips-2;
            Washed(Ravine,a,l,d,Y,wash);
            Washed(Brown,b,c,r,Y,wash);
            Tri(Ravine,d,l,r,-f);
            Tri(Ravine,d,r,c,-f);
            Tri(Ravine,a,c,b,-Y);
            Tri(Ravine,a,d,c,-Y);
        }
        int shoreDetailCost; // Additional wet edging and exposed island talus, triangles.
        float[] fallCentres; // Selected island rockfall centre chainages, m.

        // p is a world position, m. span and rise are correlation lengths, m.
        // seed identifies the field. Result is a contrast-expanded signed fraction.
        static float TuffContrast(V p,float span,float rise,int seed)
        {
            float x=TuffField(p,span,rise,seed); // Interpolated geological field.
            return 2*Ease(-.36f,.36f,x)-1;
        }

        // p,q are segment endpoints, m. a,b,c are triangle corners, m.
        // Tests an actual crossing through the triangle interior or its edge.
        static bool TuffPierce(V p,V q,V a,V b,V c)
        {
            V u=b-a,v=c-a; // Triangle edge vectors, m.
            V n=V.Cross(u,v); // Double area vector, square m.
            float x=V.Dot(p-a,n),y=V.Dot(q-a,n); // Signed plane numerators, cubic m.
            if((x>0 && y>0) || (x<0 && y<0))return false;
            float den=x-y; // Plane crossing denominator, cubic m.
            if(Abs(den)<1e-10f)return false;
            float t=x/den; // Segment intersection fraction.
            if(t<-.00001f || t>1.00001f)return false;
            V w=p+(q-p)*t-a; // Local intersection position, m.
            float area=V.Dot(n,n); // Squared double area, m4.
            if(area<1e-13f)return false;
            float r=V.Dot(V.Cross(w,v),n); // First barycentric numerator, m4.
            float s=V.Dot(V.Cross(u,w),n); // Second barycentric numerator, m4.
            float tolerance=area*.000012f; // Numerical boundary allowance, m4.
            return r>=-tolerance && s>=-tolerance && r+s<=area+tolerance;
        }

        // mesh is the displaced wall. f,g are potentially overlapping triangles.
        // Shared endpoints are excluded from the segment tests.
        static bool TuffCrosses(TuffMesh mesh,TuffFacet f,TuffFacet g)
        {
            bool a=f.A==g.A || f.A==g.B || f.A==g.C; // First shared corner flag.
            bool b=f.B==g.A || f.B==g.B || f.B==g.C; // Second shared corner flag.
            bool c=f.C==g.A || f.C==g.B || f.C==g.C; // Third shared corner flag.
            int shared=(a?1:0)+(b?1:0)+(c?1:0); // Number of common corners.
            if(shared>=2)return false;
            V x=mesh.Vertices[f.A].Point,y=mesh.Vertices[f.B].Point,
              z=mesh.Vertices[f.C].Point; // First triangle, m.
            V p=mesh.Vertices[g.A].Point,q=mesh.Vertices[g.B].Point,
              r=mesh.Vertices[g.C].Point; // Second triangle, m.
            if(!a && !b && TuffPierce(x,y,p,q,r))return true;
            if(!b && !c && TuffPierce(y,z,p,q,r))return true;
            if(!c && !a && TuffPierce(z,x,p,q,r))return true;
            bool l=g.A==f.A || g.A==f.B || g.A==f.C; // First reverse shared corner.
            bool m=g.B==f.A || g.B==f.B || g.B==f.C; // Second reverse shared corner.
            bool h=g.C==f.A || g.C==f.B || g.C==f.C; // Third reverse shared corner.
            if(!l && !m && TuffPierce(p,q,x,y,z))return true;
            if(!m && !h && TuffPierce(q,r,x,y,z))return true;
            return !h && !l && TuffPierce(r,p,x,y,z);
        }

        // s is an island station. Select separated deposits below existing cuts and scars.
        void TuffSites(Station s)
        {
            float loop=s.Loop; // Closed island perimeter, m.
            float[] targets={23,66,109,loop-256,loop-196,
                             loop-151,loop-97,loop-37}; // Principal search centres, m.
            fallCentres=new float[targets.Length];
            V[] shore=NeedleSound.Map.Land[2]; // Original island chart polygon, m.
            for(int i=0;i<targets.Length;i++) // i is a rockfall search territory.
            {
                float best=-1000; // Highest geological suitability score.
                float chosen=targets[i]; // Selected centre chainage, m.
                for(int j=-7;j<=7;j++) // j is a candidate offset, m.
                {
                    float q=targets[i]+j; // Candidate chainage, m.
                    float at=0; // Current polygon chainage, m.
                    V point=shore[0]; // Candidate chart point, m.
                    float margin=0; // Distance from the nearest polygon corner, m.
                    for(int k=0;k<shore.Length;k++) // k is a reversed polygon segment.
                    {
                        V a=shore[(shore.Length-k)%shore.Length]; // Segment start, m.
                        V b=shore[(shore.Length-k-1)%shore.Length]; // Segment end, m.
                        float length=V.Distance(a,b); // Segment length, m.
                        if(q<=at+length)
                        {
                            point=V.Lerp(a,b,Sat((q-at)/length));
                            margin=Min(q-at,at+length-q);
                            break;
                        }
                        at+=length;
                    }
                    if(margin<9.1f || ChartedWater.EN(point).X>1109)continue;
                    var trial=new Station{
                        Edge=point,Along=q,Loop=loop,Island=true
                    }; // Temporary geological sampling profile.
                    float cut=Channel(trial,.15f,false); // Existing lower drainage depth, m.
                    float chute=Channel(trial,.73f,true); // Existing upper chute depth, m.
                    int cell=(int)Floor(q/101); // Pale scar territory.
                    float axis=(cell+.5f)*101+23*R(cell,2190); // Pale scar centre, m.
                    float width=4.2f+5.2f*H(cell,2191); // Pale scar half-width, m.
                    float pale=1-Ease(.2f,1.2f,Abs(q-axis)/width); // Scar footprint coverage.
                    float score=.42f*Min(10,cut)+.34f*chute+
                                4.3f*Max(pale,Scars(point))-.045f*Abs(j); // Local suitability.
                    if(score>best)
                    {
                        best=score;
                        chosen=q;
                    }
                }
                fallCentres[i]=chosen;
            }
        }

        // s is an island shoreline profile. Result is additional toe retreat, m.
        float TuffBay(Station s)
        {
            float depth=0; // Greatest local rockfall recess, m.
            for(int i=0;i<fallCentres.Length;i++) // i is a selected rockfall centre.
            {
                float d=Abs(s.Along-fallCentres[i]); // Alongshore separation, m.
                d=Min(d,s.Loop-d);
                float half=7.35f+.61f*H(i,3801); // Recess half-width, m.
                if(d>=half)continue;
                float amount=3.32f+.61f*H(i,3802); // Full toe retreat, m.
                depth=Max(depth,amount*(1-Ease(.43f,1,d/half)));
            }
            return depth;
        }

        // s is an island station. Prepare its shared wet edge and lowest rock rows once.
        void TuffFooting(Station s)
        {
            if(!s.Island || s.Neighbours!=0 || s.OriginalEdge)return;
            if(fallCentres==null)TuffSites(s);
            V guide=Unit(s.In,-Z); // Original landward profile direction.
            float recess=TuffBay(s); // Additional rockfall pocket depth, m.
            float original=s.Foot.Y; // Original exposed foot elevation, m.
            float top=Max(s.Toe.Y,1.655f+.115f*H(s.Seed,3803)); // Dry contact elevation, m.
            float change=top-s.Toe.Y; // Required upper wet edge rise, m.
            float toeDepth=V.Dot(Flat(s.Toe-s.Wet),guide); // Wet ledge run, m.
            float correction=Max(0,.095f-toeDepth); // Minimum additional landward run, m.
            float toeMove=correction+recess; // New upper wet edge retreat, m.
            V oldToe=s.Toe; // Original upper wet point, m.
            V oldFoot=s.Foot; // Original wall foot, m.
            float run=Flat(oldFoot-oldToe).Length(); // Existing fan width, m.
            float footMove=Max(0,toeMove-Min(run*.56f,recess*.69f)); // Wall toe movement, m.
            float footRise=change*(1-Ease(.12f,2.3f,run)); // Wall foot rise, m.
            s.Toe=oldToe+guide*toeMove+Y*change;
            s.Foot=oldFoot+guide*footMove+Y*footRise;

            if(s.Beach.Length==1)
            {
                s.Foot=s.Toe;
                s.Apron=s.Toe;
                s.Beach[0]=s.Toe;
                footMove=toeMove;
                footRise=change;
            }
            else
            {
                int last=s.Beach.Length-1; // Terminal fan sample index.
                for(int j=0;j<=last;j++) // j is an original ground sample.
                {
                    float u=(float)j/last; // Ground profile fraction.
                    s.Beach[j]+=guide*Mix(toeMove,footMove,u)+Y*Mix(change,footRise,u);
                }
                s.Beach[0]=s.Toe;
                s.Beach[last]=s.Foot;
                s.Apron=s.Beach[last/2];
            }

            float ceiling=s.Beds[4].Point.Y; // First protected upper foot elevation, m.
            float available=Max(.01f,ceiling-original); // Original fine wall rise, m.
            for(int j=0;j<=4;j++) // j is a lower original bed row.
            {
                Sample v=s.Beds[j]; // Original retained surface sample.
                if(j==0)
                {
                    v.Point=s.Foot;
                    v.Vv=v.Point.Y;
                    s.Beds[j]=v;
                    continue;
                }
                if(j==4)continue;
                float u=Sat((v.Point.Y-original)/available); // Relative original foot height.
                float lift=footRise*(1-u); // Monotone elevation adjustment, m.
                float y=v.Point.Y+lift; // Revised lower wall elevation, m.
                float weight=1-Ease(3.81f,Max(4.15f,ceiling),y); // Overhang return fraction.
                float retreat=footMove*weight; // Local pocket setback, m.
                v.Point+=guide*retreat+Y*lift;
                v.Vv=v.Point.Y;
                s.Beds[j]=v;
            }
        }

        // p is a chart shore position, m. q is chainage, m. loop is perimeter, m.
        // Result is the continuous upper tide elevation, m.
        static float TuffWetHeight(V p,float q,float loop)
        {
            float broad=Region(p,3.71f,3810); // Broad wave exposure.
            float small=Region(p,1.43f,3811); // Local stain variation.
            float tooth=Region(p,.87f,3812); // Short wash variation.
            float field=.54f*broad+.29f*small+.17f*tooth; // Combined wave coverage.
            float exposed=.79f+.745f*Ease(-.49f,.49f,field); // Exposed stain height, m.
            float dry=TuffDry(q,loop); // Smoothed dry coverage.
            return Mix(exposed,.35f,dry);
        }

        public int FoldedStrips {get;private set;} // Wet strips drawn although they fold over or step too far. Tests want none.

        // a,b are island beach profiles. wet is the incoming mineral key.
        // length is the chart interval length, m.
        void TuffWet(Station a,Station b,string wet,float length)
        {
            wet=Tide;
            TuffBeachGrade(a);
            TuffBeachGrade(b);
            float left=TuffWetHeight(a.Edge,a.Along,a.Loop); // First wet elevation, m.
            float right=TuffWetHeight(b.Edge,b.Along,b.Loop); // Last wet elevation, m.
            left=Min(left,Max(.1f,a.Toe.Y-.085f));
            right=Min(right,Max(.1f,b.Toe.Y-.085f));
            const float step=.795f; // Largest height difference across one interval, m.
            int n=MaxI((int)Ceiling(length/1.43f),(int)(Abs(right-left)/step)+1); // Short wash interval count.
            var lower=new V[n+1]; // Intermediate wet boundary, m.
            var upper=new V[n+1]; // Upper stain boundary, m.
            var baseline=new V[n+1]; // Straight upper row reference, m.
            var lowerLine=new V[n+1]; // Straight lower row reference, m.
            var lift=new float[n+1]; // Requested stain edge disturbance, m.

            // s is an ordered shoreline profile. h is a wash elevation, m.
            V Contact(Station s,float h)
            {
                float u=Sat(h/Max(.001f,s.Toe.Y)); // Relative contact elevation.
                V p=V.Lerp(s.Wet,s.Toe,u); // Point on the original profile, m.
                p.Y=h;
                return p;
            }

            V ul=Contact(a,left),ur=Contact(b,right); // Shared high water endpoints, m.
            V ll=Contact(a,left*.5f),lr=Contact(b,right*.5f); // Shared middle endpoints, m.
            for(int i=0;i<=n;i++) // i is a shoreline sample.
            {
                float u=(float)i/n; // Shore interval fraction.
                baseline[i]=i==0?ul:i==n?ur:V.Lerp(ul,ur,u);
                lowerLine[i]=i==0?ll:i==n?lr:V.Lerp(ll,lr,u);
                if(i==0 || i==n)continue;
                V shore=V.Lerp(a.Edge,b.Edge,u); // Original shoreline anchor, m.
                float q=a.Along+length*u; // Local island chainage, m.
                if(q>=a.Loop)q-=a.Loop;
                float h=TuffWetHeight(shore,q,a.Loop); // Desired stain elevation, m.
                float cap=Mix(a.Toe.Y,b.Toe.Y,u)-.085f; // Dry edge clearance, m.
                lift[i]=Min(cap,h)-baseline[i].Y;
            }

            int middle=n/2; // Central contact fan division.
            float amount=1; // Retained small-scale stain relief.
            bool good=false; // Whether every face of the strip looks out to sea.
            for(int pass=0;pass<10;pass++) // pass is an orientation validation sweep.
            {
                if(pass==9)amount=0;
                for(int i=0;i<=n;i++) // i is a validated contact sample.
                {
                    upper[i]=baseline[i]+Y*(amount*lift[i]);
                    lower[i]=lowerLine[i]+Y*(amount*.5f*lift[i]);
                }
                good=TuffShoreFacing(a.Wet,b.Wet,lower[middle]) &&
                          TuffShoreFacing(upper[middle],b.Toe,a.Toe); // Central fan validity.
                for(int i=0;i<n && good;i++) // i is a candidate wash interval.
                {
                    V p=lower[i],q=lower[i+1]; // Lower interval corners, m.
                    V r=upper[i+1],s=upper[i]; // Upper interval corners, m.
                    V basePoint=i<middle?a.Wet:b.Wet; // Supporting sea-level corner, m.
                    V topPoint=i<middle?a.Toe:b.Toe; // Supporting dry edge corner, m.
                    good=TuffShoreFacing(basePoint,q,p) &&
                         TuffShoreFacing(s,r,topPoint);
                    if(p.Y>=q.Y)
                        good=good && TuffShoreFacing(p,q,r) && TuffShoreFacing(p,r,s);
                    else
                        good=good && TuffShoreFacing(p,q,s) && TuffShoreFacing(q,r,s);
                    if(Abs(s.Y-r.Y)>step)good=false;
                }
                if(good)break;
                amount*=.5f;
            }
            if(!good)FoldedStrips++;

            // mat is a shoreline key. p,q,r are ordered visible corners, m.
            void ShoreFace(string mat,V p,V q,V r)
            {
                V outward=Unit(Flat((p+q+r)/3-Summit),Z); // Local seaward unit direction.
                Tri(mat,p,q,r,outward+Y*.38f);
            }

            int before=triangles; // Original wet strip triangle count.
            for(int i=0;i<middle;i++) // i is a left wet base interval.
                ShoreFace(wet,a.Wet,lower[i+1],lower[i]);
            ShoreFace(wet,a.Wet,b.Wet,lower[middle]);
            for(int i=middle;i<n;i++) // i is a right wet base interval.
                ShoreFace(wet,b.Wet,lower[i+1],lower[i]);

            for(int i=0;i<n;i++) // i is an upper wet interval.
            {
                V p=lower[i],q=lower[i+1],r=upper[i+1],s=upper[i]; // Wet band corners, m.
                if(p.Y>=q.Y)
                {
                    ShoreFace(wet,p,q,r);
                    ShoreFace(wet,p,r,s);
                }
                else
                {
                    ShoreFace(wet,p,q,s);
                    ShoreFace(wet,q,r,s);
                }
            }

            for(int i=0;i<middle;i++) // i is a left dry contact interval.
                ShoreFace(Brown,upper[i],upper[i+1],a.Toe);
            ShoreFace(Brown,upper[middle],b.Toe,a.Toe);
            for(int i=middle;i<n;i++) // i is a right dry contact interval.
                ShoreFace(Brown,upper[i],upper[i+1],b.Toe);
            shoreDetailCost+=MaxI(0,triangles-before-2);
        }

        // a,b are adjacent island shore profiles. t,f are alongshore and seaward units.
        // length is the original chart interval length, m.
        void TuffHeap(Station a,Station b,V t,V f,float length)
        {
            if(!a.Island || fallCentres==null)return;
            for(int k=0;k<fallCentres.Length;k++) // k is an exposed rockfall site.
            {
                float q=fallCentres[k]; // Selected rockfall chainage, m.
                if(q<a.Along || q>=a.Along+length)continue;
                int seed=unchecked(7100000+k*2711); // Independent deposit identifier.
                float u=Sat((q-a.Along)/Max(.001f,length)); // Shore interval fraction.
                V edge=V.Lerp(a.Edge,b.Edge,u); // Chart shoreline centre, m.
                V toe=V.Lerp(a.Toe,b.Toe,u); // Actual recessed contact, m.
                V foot=V.Lerp(a.Foot,b.Foot,u); // Actual wall root, m.
                float shift=V.Dot(Flat(toe-edge),t); // Tangential recess displacement, m.
                edge+=t*(.73f*shift);
                float room=Max(V.Dot(edge-toe,f),V.Dot(edge-foot,f)); // Available recess run, m.
                float grade=Tan((31.5f+5.6f*H(seed,3820))*PI/180); // Resting gradient, m/m.
                float run=Min(5.85f,Max(.72f,room-.075f)); // Occupied recess run, m.
                float half=Max(run+.18f,4.72f+1.02f*H(seed,3821)); // Deposit half-width, m.
                float peak=Min(4.38f,grade*run); // Permitted upper block elevation, m.
                int previous=31+(int)(10*H(seed,3822)); // Previous site block count.
                int oldCost=8*previous; // Previous site triangle allowance.
                int reserved=30*16+8-oldCost; // Additional site allowance, triangles.
                int before=triangles-washSplits; // Triangle count before this deposit.
                float wash(V p) // p is a point on the deposit, m. Result is the wet band's top there, m.
                {
                    float s=V.Dot(p-edge,t); // Distance along the shore from the deposit's middle, m.
                    return TuffWetHeight(edge+t*s,q+s,a.Loop);
                }
                TuffCore(edge,t,f,half,run,grade,wash);

                for(int j=0;j<30;j++) // j is a supported deposit block.
                {
                    int id=seed+43*j; // Individual block variation identifier.
                    int row=j<4?0:j<9?1:j<14?2:j<18?3:j<21?4:5; // Upslope block rank.
                    int local=row==0?j:row==1?j-4:row==2?j-9:
                              row==3?j-14:row==4?j-18:j-21; // Index within the rank.
                    int number=row==0?4:row==1?5:row==2?5:
                               row==3?4:row==4?3:9; // Block count in this rank.
                    float fraction=(local+.5f+.13f*R(id,4200))/number; // Lateral rank fraction.
                    float span=row==0?Min(9.35f,1.79f*half):
                               row==1?1.61f*half:row==2?1.32f*half:
                               row==3?1.01f*half:row==4?.65f*half:
                               1.77f*half; // Width occupied by the rank, m.
                    float x=(fraction-.5f)*span; // Offset across the cone, m.
                    float size=row==0?1.12f+.31f*H(id,4201):
                               row==1?.82f+.23f*H(id,4202):
                               row==2?.68f+.22f*H(id,4203):
                               row==3?.54f+.21f*H(id,4204):
                               row==4?.39f+.23f*H(id,4205):
                               .225f+.29f*H(id,4206); // Long block half-width, m.
                    float rank=row==0?.25f:row==1?.46f:row==2?.67f:
                               row==3?.83f:row==4?.962f:
                               .28f+.61f*H(id,4207); // Nominal relative upslope position.
                    float d=Max(size*1.27f+.025f,
                                run*(rank+.043f*R(id,4208))); // Centre setback, m.
                    if(row>0)d=Min(d,Max(size*1.27f+.025f,run-.085f));
                    float flank=Max(.12f,half-Abs(x)); // Available side slope distance, m.
                    float surface=grade*Min(d,flank); // Upper deposit envelope, m.
                    float support=surface-.255f; // Packed supporting surface, m.
                    bool wet=row==0; // Partly submerged principal block flag.
                    float crest=wet?Min(1.03f,surface+.22f):
                                Min(peak,surface+.12f+.17f*H(id,4209)); // Desired ridge height, m.
                    if(row==5)
                    {
                        support=surface-.14f;
                        crest=Min(peak,surface+.19f+.19f*H(id,4210));
                    }
                    V p=edge+t*x-f*d; // Horizontal seating point, m.
                    string mat=wet?Ravine:
                               H(id,4211)>.87f?Ochre:H(id,4212)>.69f?Rust:
                               H(id,4213)>.24f?Brown:Ravine; // Weathered block mineral.
                    TuffBlock(p,t,f,size,crest,support,id,mat,wet,wash);
                }

                int actual=triangles-washSplits-before; // Completed deposit triangle count.
                int retained=MinI(actual,oldCost); // Previously allocated deposit triangles.
                shoreDetailCost+=retained;
                talusCost+=actual-retained;
                heapReserve=MaxI(0,heapReserve-reserved);
            }
        }

        // ring contains the fourth needle positions, m. steps contains natural ledge depths, m.
        // courses is the bed count. n is the ray count. seed selects fracture positions.
        static void BreakFourthBeds(V[,] ring,float[,] steps,int courses,int n,int seed)
        {
            const float limit=.385f; // Maximum individual corner movement, m.
            V origin=NeedleSound.Map.Stacks[3].Point; // Fourth needle centre, m.
            var breaks=new float[n]; // Per-ray interruption strengths.
            for(int j=1;j<courses;j++) // j is an original bedding course.
            {
                for(int i=0;i<n;i++) // i is a perimeter ray.
                {
                    float angle=Turn*i/n; // Original compass bearing, radians.
                    float mask=BrokenNeedleBed(angle,j,seed); // Surviving shallow bedding.
                    float deep=Ease(.12f,1.2f,steps[j,i]); // Natural shelf influence.
                    breaks[i]=(1-mask)*(1-.68f*deep);
                }

                int sectors=7; // Independent interruption territories per course.
                int phase=(int)(n*H(seed,j+3900)); // Course origin ray.
                for(int k=0;k<sectors;k++) // k is an interruption territory.
                {
                    int start=phase+k*n/sectors; // Unwrapped territory origin ray.
                    int end=phase+(k+1)*n/sectors; // Unwrapped territory terminal ray.
                    int centre=(start+end)/2; // Nominal interruption ray.
                    int best=centre%n; // Selected weakest crossing ray.
                    float price=float.MaxValue; // Lowest local interruption cost.
                    for(int m=centre-2;m<=centre+2;m++) // m is a potential cut ray.
                    {
                        int i=(m+n)%n; // Wrapped ray index.
                        int l=(i+n-1)%n,r=(i+1)%n; // Adjacent ray indices.
                        float depth=steps[j,i]+.31f*(steps[j,l]+steps[j,r]); // Local ledge depth, m.
                        float score=depth+.073f*Abs(m-centre)+
                                    .041f*H(seed+i,j+3901); // Interruption cost.
                        if(score<price)
                        {
                            price=score;
                            best=i;
                        }
                    }
                    breaks[best]=1;
                    breaks[(best+n-1)%n]=1;
                    breaks[(best+1)%n]=1;
                }

                for(int i=0;i<n;i++) // i is a broken bedding ray.
                {
                    float amount=breaks[i]; // Local bed interruption fraction.
                    if(amount<.001f)continue;
                    V a=ring[2*j-1,i],b=ring[2*j,i]; // Original outer and inner lips, m.
                    V lower=ring[2*j-2,i],upper=ring[2*j+1,i]; // Supporting wall corners, m.
                    V radial=Unit(Flat(a-origin),Rad(Turn*i/n)); // Outward radial direction.
                    float d=Max(0,V.Dot(a-b,radial)); // Original shelf depth, m.
                    float shift=Min(.365f,.5f*d)*amount; // Shared horizontal closure, m.
                    float remaining=Max(0,d-2*shift); // Surviving horizontal shelf, m.
                    float allowance=Sqrt(Max(0,limit*limit-shift*shift)); // Available vertical movement, m.
                    float tilt=Min(allowance,.095f+.34f*remaining)*amount; // Broken return rise, m.
                    float down=Min(tilt,Max(0,a.Y-lower.Y-.075f)); // Lower corner descent, m.
                    float up=Min(tilt,Max(0,upper.Y-b.Y-.075f)); // Upper corner rise, m.
                    V x=a-radial*shift-Y*down; // Eroded lower lip, m.
                    V y=b+radial*shift+Y*up; // Blended upper wall contact, m.
                    if(y.Y<x.Y+.018f && remaining<.11f)
                    {
                        float middle=(x.Y+y.Y)*.5f; // Mean contact elevation, m.
                        float low=middle-.012f,high=middle+.012f; // Ordered contact heights, m.
                        if(Abs(low-a.Y)<=allowance && Abs(high-b.Y)<=allowance)
                        {
                            x.Y=low;
                            y.Y=high;
                        }
                    }
                    if(x.Y<1.8f || y.Y<1.8f)
                    {
                        float radius=NeedleSound.Map.Stacks[3].Radius-.1f; // Swimmer clearance radius, m.
                        float reach=Flat(y-origin).Length(); // Upper revised radius, m.
                        if(reach>radius)y-=radial*(reach-radius);
                    }
                    if(V.DistanceSquared(a,x)<=.16f &&
                       V.DistanceSquared(b,y)<=.16f)
                    {
                        ring[2*j-1,i]=x;
                        ring[2*j,i]=y;
                    }
                }
            }
        }
        const int TuffExtra=39600; // Additional wall and talus allowance, triangles.
        int talusCost; // Additional completed fallen stone cost, triangles.

        sealed class TuffVertex
        {
            internal V Base,Point; // Undisturbed and displaced positions, m.
            internal V Guide; // Smoothed horizontal landward unit direction.
            internal V Shore; // Corresponding chart shore position, m.
            internal float Free; // Available weathering fraction.
            internal float Chip; // Hard bedding edge influence, fraction.
            internal float Shade; // Original recess coverage, fraction.
            internal float Along; // Unwrapped shore distance, m.
            internal int Line; // Continuous hard bed identifier.
            internal bool Low; // Incident original triangle reaches the wet zone.
        }

        sealed class TuffFacet
        {
            internal int A,B,C; // Ordered shared vertex indices.
            internal int Pair; // Supporting warm strip index.
            internal V Normal; // Displaced geometric unit normal.
            internal V Axis; // Continuous horizontal texture direction.
            internal bool Side; // Structural joint face flag.
            internal bool Shelf; // Hard bedding return flag.
        }

        sealed class TuffMesh
        {
            internal readonly List<TuffVertex> Vertices=new List<TuffVertex>(); // Shared wall vertices.
            internal readonly List<TuffFacet> Faces=new List<TuffFacet>(); // Ordered wall triangles.
            internal readonly Dictionary<(Station,int),int> Profiles=
                new Dictionary<(Station,int),int>(); // Original profile and row to vertex index.
            internal readonly Dictionary<(int,int),int> Owner=
                new Dictionary<(int,int),int>(); // Directed edge to incident face index.
            internal readonly SortedSet<(float,int,int)> West=
                new SortedSet<(float,int,int)>(); // Western island split priorities.
            internal readonly SortedSet<(float,int,int)> Island=
                new SortedSet<(float,int,int)>(); // Remaining island split priorities.
            internal readonly SortedSet<(float,int,int)> Mainland=
                new SortedSet<(float,int,int)>(); // Navigable mainland split priorities.
            internal List<WarmPair> Pairs; // Original supporting coastline intervals.
        }

        // s is a retained wall station. j is its original row index.
        // mesh is the shared refinement mesh. Result is a vertex index.
        static int TuffCorner(TuffMesh mesh,Station s,int j)
        {
            var key=(s,j); // Persistent profile corner identifier.
            int index; // Shared output vertex index.
            if(mesh.Profiles.TryGetValue(key,out index))return index;
            Sample p=s.Beds[j]; // Original retained geological sample.
            bool fixedPoint=s.OriginalEdge || s.Neighbours!=2 ||
                            j==0 || j==s.RimRow; // Protected boundary flag.
            bool ledge=!fixedPoint && j>=5 &&
                       (s.Rank[j]==0 || s.Rank[j]==3); // Genuine bed or pocket edge.
            float fade=Ease(0,1.9f,p.Point.Y-s.Foot.Y)*
                       Ease(0,2.8f,s.Beds[s.RimRow].Point.Y-p.Point.Y); // Boundary attenuation.
            index=mesh.Vertices.Count;
            mesh.Profiles.Add(key,index);
            mesh.Vertices.Add(new TuffVertex{
                Base=p.Point,Point=p.Point,Guide=Unit(s.In,-Z),
                Shore=s.Edge,Free=fixedPoint?0:fade,
                Chip=ledge?1:0,Shade=p.LipWeight,Along=s.Along,
                Line=ledge?s.Slab*40+j:0
            });
            return index;
        }

        // mesh is the active wall mesh. a,b are shared vertex indices.
        // pair is the supporting strip index. Result is the appropriate split queue.
        static SortedSet<(float,int,int)> TuffQueue(TuffMesh mesh,int a,int b,int pair)
        {
            WarmPair strip=mesh.Pairs[pair]; // Original strip endpoints.
            if(!strip.Left.Island)return mesh.Mainland;
            V middle=(mesh.Vertices[a].Shore+mesh.Vertices[b].Shore)*.5f; // Chart edge midpoint, m.
            V chart=ChartedWater.EN(middle); // Midpoint chart coordinates, m.
            return chart.X<=1110 || chart.Z<466?mesh.West:mesh.Island;
        }

        // mesh is the active mesh. a,b are ordered vertex indices.
        // pair identifies the underlying rock strip. Result is relative split priority.
        static float TuffPriority(TuffMesh mesh,int a,int b,int pair)
        {
            TuffVertex l=mesh.Vertices[a],r=mesh.Vertices[b]; // Edge endpoints.
            WarmPair strip=mesh.Pairs[pair]; // Geological interval.
            V delta=r.Base-l.Base; // Original edge displacement, m.
            float length=delta.Length(); // Physical edge length, m.
            if(length<.74f || l.Free+r.Free<.025f)return 0;
            float y=(l.Base.Y+r.Base.Y)*.5f; // Mean elevation, m.
            float low=1-Ease(12,29,y); // Near-water detail weight.
            float pitch=Mix(3.55f,1.31f,low); // Preferred facet width, m.
            bool lip=l.Line!=0 && l.Line==r.Line; // Continuous hard bed edge.
            bool upright=V.DistanceSquared(l.Shore,r.Shore)<.0025f; // Shared profile edge.
            V p=(l.Base+r.Base)*.5f; // Undisturbed midpoint, m.
            float weather=Ease(-.48f,.53f,Region(p+Y*y,8.8f,3410)+
                          .31f*LandNoise((p.X+.37f*p.Z)/7.9f,y/6.4f,3411)); // Broken coverage.
            float score=length/pitch*(.83f+.29f*weather); // Sampling demand.
            float border=Max(l.Free,r.Free); // Available endpoint freedom.
            score*=.38f+.62f*Ease(.035f,.58f,border);
            if(lip)
            {
                float spacing=1.17f+1.32f*H(l.Line,3412); // Local edge pitch, m.
                score=Max(score,length/spacing*1.38f);
                if(length>3.82f)score=Max(score,6+length*.19f);
            }
            if(upright && length>3.82f && strip.Left.Island)
                score=Max(score,5.8f+.21f*length);
            if(strip.Left.Mate==strip.Right)
            {
                float depth=Abs(V.Dot(delta,Unit(l.Guide+r.Guide,l.Guide))); // Side depth, m.
                score*=.91f+.22f*Ease(.42f,2.1f,depth);
            }
            if(!strip.Left.Island)
            {
                if(!CloseWarm(strip.Left) && !CloseWarm(strip.Right))return 0;
                float front=Max(strip.Left.Inset,strip.Right.Inset); // Beach width proxy, m.
                score*=Mix(1,.71f,Ease(12,29,front));
                if(lip && length>3.92f)score+=4;
            }
            return score;
        }

        // mesh is the active mesh. a,b are directed edge indices.
        // face is the incident triangle index. pair identifies its source strip.
        static void TuffAttach(TuffMesh mesh,int a,int b,int face,int pair)
        {
            mesh.Owner[(a,b)]=face;
            int other; // Opposite incident triangle index.
            if(!mesh.Owner.TryGetValue((b,a),out other))return;
            int l=MinI(a,b),r=MaxI(a,b); // Canonical edge indices.
            int owner=MinI(pair,mesh.Faces[other].Pair); // Stable source strip index.
            float score=TuffPriority(mesh,l,r,owner); // Relative refinement priority.
            if(score>0)TuffQueue(mesh,l,r,owner).Add((-score,l,r));
        }

        // mesh is the active mesh. at is the destination face index.
        // a,b,c are ordered vertex indices. pair is the original strip index.
        // axis is the horizontal texture direction. shelf and side mark real breaks.
        static void TuffPut(TuffMesh mesh,int at,int a,int b,int c,
                            int pair,V axis,bool shelf,bool side)
        {
            var face=new TuffFacet{
                A=a,B=b,C=c,Pair=pair,Axis=axis,Shelf=shelf,Side=side
            }; // Ordered refined triangle.
            if(at==mesh.Faces.Count)mesh.Faces.Add(face);
            else mesh.Faces[at]=face;
            TuffAttach(mesh,a,b,at,pair);
            TuffAttach(mesh,b,c,at,pair);
            TuffAttach(mesh,c,a,at,pair);
        }

        // mesh is the shared mesh. a,b,c are original corner indices.
        // pair is the supporting strip index.
        static void TuffOriginal(TuffMesh mesh,int a,int b,int c,int pair)
        {
            TuffVertex x=mesh.Vertices[a],y=mesh.Vertices[b],
                       z=mesh.Vertices[c]; // Original geological corners.
            V cross=V.Cross(y.Base-x.Base,z.Base-x.Base); // Double area vector, square m.
            if(cross.LengthSquared()<1e-12f)return;
            V n=V.Normalize(cross); // Original geometric normal.
            WarmPair strip=mesh.Pairs[pair]; // Original supporting strip.
            bool seam=strip.Left.Mate==strip.Right; // Structural return flag.
            V tangent=Unit(strip.Right.Edge-strip.Left.Edge,X); // Shore tangent.
            V guide=Unit(strip.Left.In+strip.Right.In,-Z); // Mean landward direction.
            V axis=seam?guide:tangent; // Stable horizontal mapping direction.
            float alignment=Abs(V.Dot(n,axis)); // Mapping compression fraction.
            if(alignment>.83f)axis=Unit(V.Cross(Y,n),tangent);
            bool shelf=Abs(n.Y)>.57f &&
                       Max(x.Chip,Max(y.Chip,z.Chip))>.5f; // Sharp bed return flag.
            if(Min(x.Base.Y,Min(y.Base.Y,z.Base.Y))<=2.4f)
                x.Low=y.Low=z.Low=true;
            TuffPut(mesh,mesh.Faces.Count,a,b,c,pair,axis,shelf,seam);
        }

        // mesh is the shared mesh. pair is a retained warm interval index.
        static void TuffStrip(TuffMesh mesh,int pair)
        {
            WarmPair strip=mesh.Pairs[pair]; // Source wall interval.
            Station l=strip.Left,r=strip.Right; // Original station profiles.
            int i=0,j=0; // Current retained left and right row indices.
            while(i<l.RimRow || j<r.RimRow)
            {
                int ia=i+1,jb=j+1; // Next retained row indices.
                while(ia<=l.RimRow && !l.Keep[ia])ia++;
                while(jb<=r.RimRow && !r.Keep[jb])jb++;
                int step=WarmAdvance(l,r,i,j); // Original strip advance.
                int a=TuffCorner(mesh,l,i),b=TuffCorner(mesh,r,j); // Current corner indices.
                if(step<0)
                {
                    TuffOriginal(mesh,a,b,TuffCorner(mesh,l,ia),pair);
                    i=ia;
                }
                else if(step>0)
                {
                    TuffOriginal(mesh,a,b,TuffCorner(mesh,r,jb),pair);
                    j=jb;
                }
                else
                {
                    int c=TuffCorner(mesh,r,jb),d=TuffCorner(mesh,l,ia); // Upper corner indices.
                    if(Diagonal(l.Beds[i].Point,r.Beds[j].Point,
                                r.Beds[jb].Point,l.Beds[ia].Point))
                    {
                        TuffOriginal(mesh,a,b,c,pair);
                        TuffOriginal(mesh,a,c,d,pair);
                    }
                    else
                    {
                        TuffOriginal(mesh,a,b,d,pair);
                        TuffOriginal(mesh,b,c,d,pair);
                    }
                    i=ia;
                    j=jb;
                }
            }
        }

        // f is an incident face. a,b are the two shared edge indices.
        // Result is the third corner index.
        static int TuffThird(TuffFacet f,int a,int b)
        {
            if(f.A!=a && f.A!=b)return f.A;
            if(f.B!=a && f.B!=b)return f.B;
            return f.C;
        }

        // mesh is the shared wall mesh. queue orders the eligible internal edges.
        // count is the requested number of two-triangle refinements.
        // Result is the number actually completed.
        static int TuffDivide(TuffMesh mesh,SortedSet<(float,int,int)> queue,int count)
        {
            int done=0; // Completed conforming edge splits.
            while(done<count && queue.Count>0)
            {
                var item=queue.Min; // Highest remaining priority and endpoint indices.
                queue.Remove(item);
                int a=item.Item2,b=item.Item3; // Canonically ordered edge indices.
                int left,right; // Opposing face indices.
                if(!mesh.Owner.TryGetValue((a,b),out left) ||
                   !mesh.Owner.TryGetValue((b,a),out right))continue;
                TuffFacet l=mesh.Faces[left],r=mesh.Faces[right]; // Incident source faces.
                int c=TuffThird(l,a,b),d=TuffThird(r,a,b); // Opposite corner indices.
                if(c==d)continue;
                TuffVertex x=mesh.Vertices[a],y=mesh.Vertices[b]; // Shared edge endpoints.
                V middle=(x.Base+y.Base)*.5f; // Undisplaced midpoint, m.
                float length=V.Distance(x.Base,y.Base); // Original edge length, m.
                float jitter=.072f*Region(middle+X*(middle.Y*.41f),1.57f,3413); // Split fraction bias.
                float u=.5f+jitter; // Deterministic position along the edge.
                V p=V.Lerp(x.Base,y.Base,u); // New underlying surface position, m.
                V guide=Unit(V.Lerp(x.Guide,y.Guide,u),x.Guide); // Smoothed guide direction.
                float along=Mix(x.Along,y.Along,u); // Interpolated shore distance, m.
                float loop=mesh.Pairs[l.Pair].Left.Loop; // Closed coastline length, m.
                if(loop>0 && Abs(x.Along-y.Along)>loop*.5f)
                {
                    float q=x.Along<y.Along?x.Along+loop:x.Along; // First unwrapped distance, m.
                    float w=y.Along<x.Along?y.Along+loop:y.Along; // Second unwrapped distance, m.
                    along=Mix(q,w,u);
                    if(along>=loop)along-=loop;
                }
                int line=x.Line!=0 && x.Line==y.Line?x.Line:0; // Shared hard bed identifier.
                float fade=Mix(x.Free,y.Free,u); // Interpolated boundary freedom.
                float chip=line!=0?1:Mix(x.Chip,y.Chip,u)*
                           (1-.68f*Ease(.45f,2.2f,length)); // Local hard edge influence.
                bool low=x.Low && y.Low; // Fully protected wet edge flag.
                int m=mesh.Vertices.Count; // New shared midpoint index.
                mesh.Vertices.Add(new TuffVertex{
                    Base=p,Point=p,Guide=guide,Shore=V.Lerp(x.Shore,y.Shore,u),
                    Free=fade,Chip=chip,Shade=Mix(x.Shade,y.Shade,u),
                    Along=along,Line=line,Low=low
                });

                mesh.Owner.Remove((a,b));
                mesh.Owner.Remove((b,a));
                TuffPut(mesh,left,a,m,c,l.Pair,l.Axis,l.Shelf,l.Side);
                TuffPut(mesh,right,b,m,d,r.Pair,r.Axis,r.Shelf,r.Side);
                TuffPut(mesh,mesh.Faces.Count,m,b,c,l.Pair,l.Axis,l.Shelf,l.Side);
                TuffPut(mesh,mesh.Faces.Count,m,a,d,r.Pair,r.Axis,r.Shelf,r.Side);
                done++;
            }
            return done;
        }

        // p is an undisplaced rock position, m. span and rise are correlation lengths, m.
        // seed identifies the weathering field. Result is a signed fraction.
        static float TuffField(V p,float span,float rise,int seed)
        {
            float y=p.Y/rise; // Vertical lattice coordinate.
            int k=(int)Floor(y); // Lower elevation lattice index.
            float t=Frac(y); // Height interpolation fraction.
            t=t*t*(3-2*t);
            float a=Region(p,span,seed+k*137); // Lower horizontal field.
            float b=Region(p,span,seed+(k+1)*137); // Upper horizontal field.
            return Mix(a,b,t);
        }

        // v is a shared geological vertex. Result is its weathered position, m.
        static V TuffWeather(TuffVertex v)
        {
            V p=v.Base; // Original geological position, m.
            if(v.Free<=0 || v.Low || p.Y<=2.4f)return p;
            float y=p.Y; // Original elevation, m.
            V w=p+new V(.117f*y,0,-.083f*y); // Inclined runoff coordinates, m.
            float broad=TuffField(w,8.7f,8.1f,3501); // Large weathering province.
            float mass=TuffContrast(w,3.47f,3.86f,3502); // Principal erosion relief.
            float rib=TuffContrast(w,1.74f,4.15f,3503); // Persistent vertical rib field.
            float wash=TuffContrast(p,2.43f,1.83f,3504); // Scoop field.
            float fine=TuffContrast(w,1.19f,1.37f,3505); // Smaller weathered facets.
            float broken=Ease(-.39f,.015f,broad+.073f*mass); // Active erosion coverage.
            float calm=.32f+.68f*broken; // Local relief multiplier.
            float drift=.21f*Region(p,7.3f,3506)+
                        .073f*Region(p,2.61f,3507); // Local bedding deflection, m.
            float bed=y+drift+.021f*p.X-.013f*p.Z; // Bed elevation, m.
            float strata=Field(bed/1.31f,3508); // Relative bed strength.
            float soft=Ease(-.34f,.34f,strata+.14f*wash); // Soft bed coverage.
            float pit=Ease(-.08f,.79f,wash+.19f*fine); // Scoop coverage.
            float stub=Ease(.16f,.77f,TuffContrast(w,2.06f,.93f,3509)); // Resistant bed coverage.
            float scallop=TuffContrast(w,1.03f,.91f,3510); // Lip damage field.
            float bite=.105f+.49f*Ease(-.62f,.64f,scallop); // Lip chip depth, m.
            float scoop=(.31f+.47f*pit)*soft*(1-.87f*v.Chip); // Soft bed retreat, m.
            float relief=.405f*mass+.218f*rib+.124f*fine+
                         .19f*pit-.195f*stub; // Coherent slab relief, m.
            float depth=calm*(relief+scoop)+
                        v.Chip*(bite-.19f); // Signed landward retreat, m.
            float fade=Ease(0,.61f,v.Free)*Ease(2.4f,3.85f,y); // Boundary protection.
            depth=Max(-.54f,Min(1.19f,depth))*fade;
            float clearance=V.Dot(Flat(p-v.Shore),v.Guide); // Original landward distance, m.
            depth=Max(depth,Min(0,.055f-clearance));

            V shore=v.Shore; // Undeformed shore reference, m.
            V tangent=Unit(V.Cross(v.Guide,Y),X); // Alongshore direction.
            float level=.71f*TuffContrast(shore+Y*y,2.13f,6.8f,3541)+
                        .29f*TuffContrast(shore+Y*y,1.17f,4.5f,3542); // Broken bed elevation field.
            float lift=(.135f+.258f*v.Chip)*level*fade; // Vertical fracture movement, m.
            float wave=.73f*TuffContrast(shore+Y*(y+lift),5.8f,1.83f,3543)+
                       .27f*TuffContrast(shore+Y*(y+lift),3.7f,1.19f,3544); // Joint wander field.
            float slip=.43f*wave*fade; // Alongshore fracture movement, m.
            V q=p+v.Guide*depth+tangent*slip+Y*lift; // Proposed weathered corner, m.
            if(q.Y<2.4f)q.Y=2.4f;
            if(depth<0 || clearance<1.1f)
            {
                if(Outside(q)>.025f)
                    q=p+v.Guide*Max(0,depth)+Y*lift;
            }
            return q;
        }

        // mesh holds the original conforming wall and the proposed weathered positions.
        // Every affected face is revisited after a shared corner loses displacement.
        static void TuffSettle(TuffMesh mesh)
        {
            const float cell=3.6f; // Collision grid cell width, m.
            int count=mesh.Vertices.Count; // Number of shared rock vertices.
            int total=mesh.Faces.Count; // Number of rock triangles.
            var delta=new V[count]; // Requested displacement vectors, m.
            var scale=new float[count]; // Remaining weathering fractions.
            var head=new int[count]; // First incident triangle corner per vertex.
            var next=new int[3*total]; // Linked incident corner indices.
            var original=new V[total]; // Original double area vectors, square m.
            var low=new V[total]; // Current minimum triangle coordinates, m.
            var high=new V[total]; // Current maximum triangle coordinates, m.
            var lower=new V[total]; // Swept minimum coordinates, m.
            var upper=new V[total]; // Swept maximum coordinates, m.
            var pending=new bool[total]; // Outstanding validation flags.
            var stamps=new int[total]; // Last broad-phase query identifiers.
            var work=new Queue<int>(total); // Faces requiring validation.
            var grid=new Dictionary<(int,int,int),List<int>>(); // Swept spatial collision buckets.
            int stamp=0; // Current broad-phase query identifier.

            // On every core, because a crew may be waiting for the coast. Each vertex writes only its own entries.
            Parallel.For(0,count,i=> // i is an original or refined vertex.
            {
                TuffVertex v=mesh.Vertices[i]; // Current weathered vertex.
                V p=TuffWeather(v); // Requested position, m.
                delta[i]=p-v.Base;
                scale[i]=delta[i].LengthSquared()>1e-12f?1:0;
                v.Point=p;
                head[i]=-1;
            });

            // f is a wall triangle. True while one of its corners is displaced.
            bool Moved(TuffFacet f)=>scale[f.A]+scale[f.B]+scale[f.C]>0;

            // i is an incident triangle index.
            void Bounds(int i)
            {
                TuffFacet f=mesh.Faces[i]; // Current triangle.
                V a=mesh.Vertices[f.A].Point,b=mesh.Vertices[f.B].Point,
                  c=mesh.Vertices[f.C].Point; // Current corners, m.
                low[i]=V.Min(a,V.Min(b,c));
                high[i]=V.Max(a,V.Max(b,c));
            }

            // i is a changed face index.
            void Schedule(int i)
            {
                if(pending[i])return;
                pending[i]=true;
                work.Enqueue(i);
            }

            // vertex is a shared vertex index. factor is the permitted relief fraction.
            void Reduce(int vertex,float factor)
            {
                if(scale[vertex]<=0)return;
                float value=scale[vertex]*factor; // Reduced displacement fraction.
                if(value<.12f)value=0;
                scale[vertex]=value;
                TuffVertex v=mesh.Vertices[vertex]; // Current shared corner.
                v.Point=v.Base+delta[vertex]*value;
                for(int k=head[vertex];k>=0;k=next[k]) // k is an incident corner.
                {
                    int at=k/3; // Incident triangle index.
                    Bounds(at);
                    Schedule(at);
                }
            }

            // f is a conflicting triangle. factor is the permitted relief fraction.
            void Retreat(TuffFacet f,float factor)
            {
                Reduce(f.A,factor);
                Reduce(f.B,factor);
                Reduce(f.C,factor);
            }

            for(int i=0;i<total;i++) // i is a wall triangle.
            {
                TuffFacet f=mesh.Faces[i]; // Current source face.
                V a=mesh.Vertices[f.A].Base,b=mesh.Vertices[f.B].Base,
                  c=mesh.Vertices[f.C].Base; // Original corners, m.
                original[i]=V.Cross(b-a,c-a);
                Bounds(i);
                lower[i]=V.Min(low[i],V.Min(a,V.Min(b,c)));
                upper[i]=V.Max(high[i],V.Max(a,V.Max(b,c)));
                for(int j=0;j<3;j++) // j is an ordered corner index.
                {
                    int v=j==0?f.A:j==1?f.B:f.C; // Shared vertex index.
                    int k=3*i+j; // Linked corner index.
                    next[k]=head[v];
                    head[v]=k;
                }
                V lo=lower[i]/cell,hi=upper[i]/cell; // Swept lattice bounds, cells.
                int x0=(int)Floor(lo.X),x1=(int)Floor(hi.X); // East cell bounds.
                int y0=(int)Floor(lo.Y),y1=(int)Floor(hi.Y); // Vertical cell bounds.
                int z0=(int)Floor(lo.Z),z1=(int)Floor(hi.Z); // North cell bounds.
                for(int x=x0;x<=x1;x++) // x is an east cell index.
                for(int y=y0;y<=y1;y++) // y is a vertical cell index.
                for(int z=z0;z<=z1;z++) // z is a north cell index.
                {
                    var key=(x,y,z); // Spatial cell identifier.
                    List<int> bucket; // Incident face indices.
                    if(!grid.TryGetValue(key,out bucket))
                    {
                        bucket=new List<int>(8);
                        grid.Add(key,bucket);
                    }
                    bucket.Add(i);
                }
                if(Moved(f))Schedule(i);
            }

            while(work.Count>0)
            {
                int i=work.Dequeue(); // Face awaiting final validation.
                pending[i]=false;
                TuffFacet f=mesh.Faces[i]; // Current face.
                bool moved=Moved(f); // A face back at its original place can still cross one that is not.
                V a=mesh.Vertices[f.A].Point,b=mesh.Vertices[f.B].Point,
                  c=mesh.Vertices[f.C].Point; // Proposed corners, m.
                V after=V.Cross(b-a,c-a); // Proposed double area, square m.
                float area=original[i].LengthSquared(); // Original squared double area, m4.
                if(moved && (V.Dot(original[i],after)<.095f*area ||
                   after.LengthSquared()<.012f*area))
                {
                    Retreat(f,.47f);
                    continue;
                }

                V lo=low[i]/cell,hi=high[i]/cell; // Current grid coordinates, cells.
                int x0=(int)Floor(lo.X),x1=(int)Floor(hi.X); // East cell bounds.
                int y0=(int)Floor(lo.Y),y1=(int)Floor(hi.Y); // Vertical cell bounds.
                int z0=(int)Floor(lo.Z),z1=(int)Floor(hi.Z); // North cell bounds.
                bool conflict=false; // Intersecting face flag.
                stamp++;
                for(int x=x0;x<=x1 && !conflict;x++) // x is an east cell index.
                for(int y=y0;y<=y1 && !conflict;y++) // y is a vertical cell index.
                for(int z=z0;z<=z1 && !conflict;z++) // z is a north cell index.
                {
                    List<int> bucket=grid[(x,y,z)]; // Potentially overlapping faces.
                    for(int k=0;k<bucket.Count;k++) // k is a collision candidate.
                    {
                        int j=bucket[k]; // Candidate face index.
                        if(j==i || stamps[j]==stamp)continue;
                        stamps[j]=stamp;
                        if(pending[j] && j<i)continue;
                        if(low[i].X>high[j].X || high[i].X<low[j].X ||
                           low[i].Y>high[j].Y || high[i].Y<low[j].Y ||
                           low[i].Z>high[j].Z || high[i].Z<low[j].Z)continue;
                        TuffFacet g=mesh.Faces[j]; // Potential opposing rock face.
                        if(!moved && !Moved(g))continue; // The original wall stands as it was.
                        if(!TuffCrosses(mesh,f,g))continue;
                        Retreat(f,.4f);
                        Retreat(g,.4f);
                        if(!moved)Schedule(i); // It may cross another moved face too.
                        conflict=true;
                        break;
                    }
                }
            }
        }

        // f is a displaced wall face. a,b,c are its shared geological corners.
        // strip identifies its original material province. Result is a mineral key.
        static string TuffMineral(TuffFacet f,TuffVertex a,TuffVertex b,
                                  TuffVertex c,WarmPair strip)
        {
            V p=(a.Point+b.Point+c.Point)/3; // Displaced triangle centre, m.
            float height=p.Y; // Mean elevation, m.
            float q=strip.Left.Along; // Strip origin chainage, m.
            V tangent=Unit(strip.Right.Edge-strip.Left.Edge,X); // Shore unit tangent.
            V shore=(a.Shore+b.Shore+c.Shore)/3; // Original mapped shoreline point, m.
            q+=V.Dot(shore-strip.Left.Edge,tangent);
            float shade=(a.Shade+b.Shade+c.Shade)/3; // Original recess coverage.
            float cut=.5f*(strip.Left.Cut+strip.Right.Cut); // Ravine coverage.
            int province=strip.Left.Island?2190:2200; // Mineral province identifier.
            int cell=(int)Floor(q/101); // Scar territory index.
            float axis=(cell+.5f)*101+23*R(cell,province); // Scar centre chainage, m.
            float width=4.2f+5.2f*H(cell,province+1); // Scar half-width, m.
            float high=Min(strip.Left.Head.Y,strip.Right.Head.Y); // Available height, m.
            float centre=high*(.37f+.32f*H(cell,province+2)); // Scar centre elevation, m.
            float radius=5.3f+6.2f*H(cell,province+3); // Scar half-height, m.
            float xScar=(q-axis+.94f*Sin(height*.43f+cell))/width; // Relative scar coordinate.
            float yScar=(height-centre+1.3f*Sin(q*.39f))/radius; // Relative scar elevation.
            float mineral=.62f*LandNoise(q/16.3f,height/23.7f,province+4)+
                          .38f*Field(q/9.1f,province+5); // Iron stain field.
            float damp=TuffField(p+X*(height*.13f),2.6f,6.9f,3530); // Runoff coverage.
            V sea=Unit(V.Cross(tangent,Y),-strip.Left.In); // Seaward direction.
            string mat=mineral+.12f*damp>.12f?Rust:Brown; // Main mineral key.
            if(xScar*xScar+yScar*yScar<1+.12f*damp &&
               height>5 && height<high-3)mat=Ochre;
            if(shade>.45f || cut>.64f || f.Normal.Y<-.42f ||
               (height<3.1f && f.Normal.Y>.48f) ||
               (damp>.69f && cut>.24f))mat=Ravine;
            if(f.Side && V.Dot(f.Normal,sea)<.43f && mineral<.17f)mat=Ravine;
            if(!f.Side && f.Normal.Y<-.83f && shade>.61f)mat=Joint;
            return mat;
        }

        // mesh is the displaced wall. head and next are linked incident corners.
        // vertex is a shared vertex index. face is the current triangle.
        // Result is the local normal inside the same surviving rock surface.
        static V TuffNormal(TuffMesh mesh,int[] head,int[] next,int vertex,TuffFacet face)
        {
            const float crease=.819152f; // Cosine of the 35 degree fracture threshold.
            V sum=V.Zero; // Weighted incident unit normals.
            for(int k=head[vertex];k>=0;k=next[k]) // k is an incident triangle corner.
            {
                TuffFacet f=mesh.Faces[k/3]; // Adjacent weathered face.
                float dot=V.Dot(face.Normal,f.Normal); // Dihedral cosine.
                if(dot<crease)continue;
                if(face.Shelf!=f.Shelf)continue;
                if(face.Side!=f.Side && dot<.965f)continue;
                int a=k%3==0?f.B:k%3==1?f.C:f.A; // Next corner index.
                int b=k%3==0?f.C:k%3==1?f.A:f.B; // Previous corner index.
                V p=mesh.Vertices[vertex].Point; // Common vertex position, m.
                V u=mesh.Vertices[a].Point-p,v=mesh.Vertices[b].Point-p; // Incident edges, m.
                float area=V.Cross(u,v).Length(); // Double area, square m.
                float angle=Atan2(area,V.Dot(u,v)); // Corner angle, radians.
                float weight=angle*(.82f+.18f*Min(2,Sqrt(area))); // Corner weight.
                sum+=f.Normal*weight;
            }
            return Unit(sum,face.Normal);
        }

        // p is a displaced geological position, m. face is its source triangle.
        // mat is the selected mineral key. Result is texture coordinates in repeats.
        static UV TuffUV(V p,TuffFacet face,string mat)
        {
            if(Abs(face.Normal.Y)>.76f)return Project(p,Y,mat);
            float k=Scale(mat); // Physical repeat distance, m.
            float u=V.Dot(p,face.Axis); // Horizontal surface distance, m.
            float v=p.Y+.016f*p.X-.011f*p.Z+
                    .041f*Region(p,5.7f,3531); // Nearly level bedding elevation, m.
            return new UV((u+.043f*Sin(v*.39f))/k,v/k);
        }

        // Finish of one wall triangle.
        struct TuffLook
        {
            internal string Mat; // Mineral key.
            internal V Na,Nb,Nc; // Smooth corner normals.
            internal UV Ua,Ub,Uc; // Corner texture coordinates, repeats.
        }

        // mesh is the finished conforming wall triangulation.
        void TuffDraw(TuffMesh mesh)
        {
            TuffSettle(mesh);
            var head=new int[mesh.Vertices.Count]; // First incident corner per vertex.
            var next=new int[3*mesh.Faces.Count]; // Next incident corner per corner.
            for(int i=0;i<head.Length;i++)head[i]=-1; // i is a shared vertex index.
            for(int i=0;i<mesh.Faces.Count;i++) // i is a refined face.
            {
                TuffFacet f=mesh.Faces[i]; // Current oriented triangle.
                V a=mesh.Vertices[f.A].Point,b=mesh.Vertices[f.B].Point,
                  c=mesh.Vertices[f.C].Point; // Actual weathered corners, m.
                f.Normal=Unit(V.Cross(b-a,c-a),Y);
                for(int j=0;j<3;j++) // j is a triangle corner.
                {
                    int v=j==0?f.A:j==1?f.B:f.C; // Shared vertex index.
                    int k=3*i+j; // Linked corner index.
                    next[k]=head[v];
                    head[v]=k;
                }
            }

            var looks=new TuffLook[mesh.Faces.Count]; // Finish of each face.
            Parallel.For(0,looks.Length,i=> // i is a finished visible triangle. Each writes only its own entry.
            {
                TuffFacet f=mesh.Faces[i]; // Displaced triangle.
                TuffVertex a=mesh.Vertices[f.A],b=mesh.Vertices[f.B],
                           c=mesh.Vertices[f.C]; // Shared geological vertices.
                string mat=TuffMineral(f,a,b,c,mesh.Pairs[f.Pair]); // Actual mineral key.
                looks[i]=new TuffLook{
                    Mat=mat,
                    Na=TuffNormal(mesh,head,next,f.A,f),
                    Nb=TuffNormal(mesh,head,next,f.B,f),
                    Nc=TuffNormal(mesh,head,next,f.C,f),
                    Ua=TuffUV(a.Point,f,mat),Ub=TuffUV(b.Point,f,mat),Uc=TuffUV(c.Point,f,mat)
                };
            });
            for(int i=0;i<looks.Length;i++) // i is a finished visible triangle. One by one, because their order decides the pieces.
            {
                TuffFacet f=mesh.Faces[i]; // Displaced triangle.
                TuffLook l=looks[i]; // Its finish.
                T(l.Mat,mesh.Vertices[f.A].Point,mesh.Vertices[f.B].Point,mesh.Vertices[f.C].Point,V.Zero,
                  l.Ua,l.Ub,l.Uc,l.Na,l.Nb,l.Nc);
            }
        }

        // a,b are adjacent warm profiles. tangent and sea are horizontal unit axes.
        // length is the chart interval length, m. fan is scree coverage.
        void TuffFall(Station a,Station b,V tangent,V sea,float length,float fan)
        {
            if(length<1.04f || a.OriginalEdge || b.OriginalEdge)return;
            if(!a.Island && !CloseWarm(a) && !CloseWarm(b))return;
            int ceiling=a.Island?5104-heapReserve:1088; // Remaining secondary talus limit, triangles.
            if(talusCost+16>ceiling)return;
            float mid=a.Along+.5f*length; // Interval centre chainage, m.
            int province=a.Island?2190:2200; // Original mineral scar province.
            int cell=(int)Floor(mid/101); // Pale scar territory index.
            float axis=(cell+.5f)*101+23*R(cell,province); // Pale scar centre, m.
            float width=4.2f+5.2f*H(cell,province+1); // Scar half-width, m.
            float scar=1-Ease(width*.42f,width+4.3f,Abs(mid-axis)); // Scar footprint.
            scar=Max(scar,Max(a.Scar,b.Scar));
            float drainage=Max(a.Cut,b.Cut); // Gully coverage.
            float supply=Max(fan,Max(scar,.81f*drainage)); // Local rockfall supply.
            float reach=Max(Flat(a.Foot-a.Edge).Length(),
                            Flat(b.Foot-b.Edge).Length()); // Available foreshore width, m.
            float pocket=Ease(.3f,2.7f,reach); // Available ground coverage.
            int seed=unchecked(3900000+a.Seed*47); // Independent rockfall seed.
            float chance=(.035f+.57f*supply+.29f*fan)*
                         (.57f+.43f*pocket)*Min(1,length/3.4f); // Deposit probability.
            if(!a.Island)chance*=.56f;
            if(H(seed,3600)>chance)return;

            if(a.Island && fallCentres!=null)
            {
                for(int i=0;i<fallCentres.Length;i++) // i is a principal island deposit.
                {
                    float distance=Abs(mid-fallCentres[i]); // Alongshore separation, m.
                    if(Min(distance,a.Loop-distance)<7.3f)return;
                }
            }

            int count=4+(int)(4*supply+3*H(seed,3601)); // Secondary deposit block count.
            float centre=.28f+.44f*H(seed,3602); // Alongshore deposit fraction.
            float grade=Tan((30+8*H(seed,3603))*PI/180); // Resting slope, m/m.
            float spread=1.51f+2.31f*H(seed,3604); // Deposit half-width, m.
            float run=Min(4.7f,Max(1.15f,reach*.82f)); // Available upslope run, m.

            // p is a point on a fragment, m. Result is the wet band's top there, m.
            float Wash(V p)
            {
                float s=V.Dot(p-a.Edge,tangent); // Distance along the shore from the interval's start, m.
                return TuffWetHeight(a.Edge+tangent*s,a.Along+s,a.Loop);
            }
            System.Func<V,float> wash=a.Island?Wash:(System.Func<V,float>)null; // Only the island has the band.

            for(int k=0;k<count && talusCost+16<=ceiling;k++) // k is a fallen fragment.
            {
                int id=seed+k*113; // Individual block variation identifier.
                bool wet=k<2; // Intertidal block flag.
                float size=k==0?.94f+.43f*H(id,3607):
                           k==1?.61f+.47f*H(id,3608):
                           .25f+.83f*Pow(H(id,3609),1.91f); // Long half-width, m.
                float side=spread*R(id,3610); // Lateral position, m.
                float u=Sat(centre+side/Max(.1f,length)); // Supporting shore fraction.
                float drift=side-(u-centre)*length; // Remaining lateral offset, m.
                V edge=V.Lerp(a.Edge,b.Edge,u)+tangent*drift; // Shore anchor, m.
                V foot=V.Lerp(a.Foot,b.Foot,u)+tangent*drift; // Wall root, m.
                float available=Max(.05f,V.Dot(edge-foot,sea)); // Local ground run, m.
                float rank=wet?0:Sat((k-1f)/(count-1)); // Relative upslope rank.
                float distance=1.27f*size+.05f+
                               rank*run*(.69f+.29f*H(id,3611)); // Landward distance, m.
                V p=edge-sea*distance; // Provisional block centre, m.
                float v=Sat(distance/Max(.15f,available)); // Ground contact fraction.
                V ground=V.Lerp(BeachPoint(a,v),BeachPoint(b,v),u); // Supporting ground, m.
                float slope=grade*Max(0,distance-.27f)*
                            (1-.42f*Sat(Abs(side)/spread)); // Deposit surface elevation, m.
                float support=wet?-.21f:Max(.02f,ground.Y-.12f*size); // Seat elevation, m.
                float crest=wet?.73f*size:
                            Max(support+.43f*size,Min(support+.87f*size,slope+.47f*size)); // Block top, m.
                string mat=wet?(k==0 || a.Island?Ravine:Tide):
                           scar>.61f && H(id,3612)>.68f?Ochre:
                           H(id,3613)>.76f?Rust:H(id,3614)>.31f?Brown:Ravine; // Mineral key.
                int before=triangles-washSplits; // Triangle count before this block.
                TuffBlock(p,tangent,sea,size,crest,support,id,mat,wet,wash);
                talusCost+=triangles-washSplits-before;
            }
        }

        // angle is a ray bearing, radians. course is a geological bed index.
        // seed selects the stack. Result is the surviving shallow shelf fraction.
        static float BrokenNeedleBed(float angle,int course,int seed)
        {
            float phase=Turn*H(seed,3700+course); // Independent course rotation, radians.
            float x=Frac((angle+phase)/Turn)*6; // Angular territory coordinate.
            int k=(int)Floor(x); // Angular territory index.
            float t=Frac(x); // Position inside the territory.
            float centre=.5f+.093f*R(seed+course*31,k+3701); // Surviving lip centre fraction.
            float width=.19f+.16f*H(seed+course*37,k+3710); // Surviving half-width fraction.
            float mask=1-Ease(.54f*width,width,Abs(t-centre)); // Short ledge coverage.
            float field=LandNoise(Cos(angle)*3.71f+course*.71f,
                                  Sin(angle)*3.71f-course*.39f,seed+3720); // Local erosion field.
            return mask*Ease(-.66f,.26f,field+.23f);
        }

        // ring contains original needle positions, m. steps contains geological depths, m.
        // courses is the original bed count. n is the ray count. seed selects angular erosion.
        static void BreakNeedleBeds(V[,] ring,float[,] steps,int courses,int n,int seed)
        {
            if(seed==313000)
            {
                BreakFourthBeds(ring,steps,courses,n,seed);
                return;
            }
            for(int j=1;j<courses;j++) // j is a geological course.
            {
                for(int i=0;i<n;i++) // i is a perimeter ray.
                {
                    float angle=Turn*i/n; // Ray bearing, radians.
                    float mask=BrokenNeedleBed(angle,j,seed); // Surviving angular bedding fraction.
                    float natural=Ease(.075f,.43f,steps[j,i]); // Authored buttress shelf coverage.
                    float keep=Max(mask,natural); // Retained radial step fraction.
                    if(keep>=.9999f)continue;
                    V lower=ring[2*j-2,i]; // Previous supporting ledge, m.
                    V outer=ring[2*j-1,i]; // Original outer lip, m.
                    V inner=ring[2*j,i]; // Original inner lip, m.
                    float rise=inner.Y-lower.Y; // Available upright interval, m.
                    if(rise<.075f)continue;
                    float u=Sat((outer.Y-lower.Y)/rise); // Original relative lip elevation.
                    u=Max(.77f,Min(.974f,u));
                    V flush=V.Lerp(lower,inner,u); // Continuous wall section, m.
                    ring[2*j-1,i]=V.Lerp(flush,outer,keep);
                }
            }
        }

        // id is a slab identifier. k is a vertical block index.
        // Result is the coherent block offset from its slab datum, m.
        static float BlockOffset(int id,int k)
        {
            int level=(int)(3*H(id,2740)); // Initial depth level.
            for(int j=0;j<k;j++) // j is an intervening block boundary.
            {
                if(level==0)level=1;
                else if(level==2)level=1;
                else level=H(id,2741+j)<.5f?0:2;
            }
            float phase=(id&1)==0?-.52f:.52f; // Interleaved bank displacement, m.
            float scale=1.57f+.46f*H(id,2747); // Local step spacing, m.
            return phase+(level-1)*scale+.14f*R(id,2750+k);
        }

        // s is a warm profile. k is the vertical block index.
        // Result is a persistent block displacement, m.
        static float SlabOffset(Station s,int k)
        {
            float mass=s.Island?.92f*CoastField(s,16.7f,2758):s.Relief; // Broad mass relief, m.
            float lean=.26f*R(s.Slab,2759); // Persistent slab bias, m.
            return mass+lean+BlockOffset(s.Slab,k);
        }

        // q,start,width,depth are shore coordinates and dimensions, m.
        // id is the independent bay variation identifier.
        static float InletDepth(float q,float start,float width,float depth,int id)
        {
            float x=q-start; // Distance from the western profile boundary, m.
            if(x<=0 || x>=width)return 0;
            float left=8.4f+3.6f*H(id,2300); // First flank run, m.
            float right=8.6f+3.4f*H(id,2301); // Second flank run, m.
            float a=Sat(x/left),b=Sat((width-x)/right); // Flank fractions.
            float t=Sat((x-left)/(width-left-right)); // Back-wall fraction.
            float first=.27f+.14f*H(id,2302); // First buttress position.
            float second=.66f+.14f*H(id,2303); // Second buttress position.
            float w=Min(.23f,9.8f/(width-left-right)); // Relative buttress half-width.
            float p=1-Ease(.29f,1,Abs(t-first)/w); // First buttress coverage.
            float r=1-Ease(.21f,1,Abs(t-second)/w); // Second buttress coverage.
            float relief=(3.4f+2.3f*H(id,2304))*p; // First projection, m.
            if(width>73)relief=Max(relief,(3.2f+2.6f*H(id,2305))*r);
            float rough=.67f*Field(x/8.7f,id+2306)*Sin(PI*t); // Back relief, m.
            return Max(0,Min(a,b)*(depth-relief+rough));
        }

        // s is a mainland profile. u is relative wall height.
        // Result is the additional inward displacement, m.
        static float SoundCleft(Station s,float u)
        {
            if(s.Island || s.GorgeDepth<=0)return 0;
            float v=Ease(.025f,.97f,u); // Narrowing fraction.
            float width=Mix(s.GorgeWidth,4.7f+.6f*Sin(s.GorgeDrop),v); // Half-width, m.
            float bend=1.13f*Sin(PI*u)*Sin(5.8f*u+s.GorgeDrop); // Axis bend, m.
            float x=Abs(s.Gorge-bend)/Max(1,width); // Relative cross-channel distance.
            float floor=1-Ease(.22f,.35f,x); // Central floor coverage.
            float inner=1-Ease(.38f,.57f,x); // Inner shoulder coverage.
            float outer=1-Ease(.68f,1,x); // Outer shoulder coverage.
            float rib=1-Ease(.52f,.71f,x); // Intermediate bench coverage.
            float shape=.22f*floor+.39f*inner+.13f*rib+.26f*outer; // Incision fraction.
            float climb=.81f+.19f*Ease(.08f,.8f,u); // Floor retreat fraction.
            float branch=s.Tributary*Ease(.14f,.68f,u); // Side incision, m.
            return s.GorgeDepth*climb*shape+branch;
        }

        // line is the original refined mainland coast.
        static void CutInlets(List<Station> line)
        {
            V[] path=CoastPath(); // Chart control vertices, m.
            var chain=new float[path.Length]; // Chart vertex chainages, m.
            for(int i=1;i<path.Length;i++) // i is a chart vertex.
                chain[i]=chain[i-1]+V.Distance(path[i-1],path[i]);

            var plans=new float[,]{
                {2,41,113,22.6f},
                {5,112,105,21.8f},
                {6,25,70,19.4f},
                {6,131,61,21.3f},
                {7,25,83,23.6f},
                {7,151,70,19.8f},
                {8,29,126,22.8f},
                {9,35,119,20.7f},
                {11,42,67,18.9f},
                {12,34,78,21.1f},
                {18,78,97,23.3f},
                {19,19,52,18.4f},
                {22,34,140,23.9f},
                {23,39,154,22.4f}
            }; // Segment, entrance offset, frontage and penetration, m.
            float[] axes={chain[18]+121.5f,chain[8]+106.2f,
                          chain[22]+117.4f}; // Principal gully axes, m.
            float[] widths={12.7f,10.6f,14.2f}; // Gully foot half-widths, m.
            float[] depths={20.2f,17.6f,22.1f}; // Upper gully depths, m.
            float[] drops={15.4f,12.6f,16.3f}; // Full crest notch depths, m.
            float[] offsets={-18,-15,-12,-10,-8,-6.4f,-5,-3.5f,-2,
                             -.7f,.65f,2.1f,3.6f,5.1f,6.6f,8.3f,10.4f,
                             12.5f,15,18}; // Gully sampling offsets, m.
            int number=plans.GetLength(0); // Number of large bays.
            var start=new float[number]; // Bay entrance chainages, m.
            for(int i=0;i<number;i++) // i is a bay index.
                start[i]=chain[(int)plans[i,0]]+plans[i,1];

            float contact=-10000; // Previous geological contact, m.
            for(int i=0;i<line.Count;i++) // i is a forward contact sample.
            {
                Station s=line[i]; // Current original station.
                if(s.Basalt || (i>0 && line[i-1].Basalt))contact=s.Along;
                if(!s.Basalt)s.Contact=s.Along-contact;
            }
            contact=100000;
            for(int i=line.Count-1;i>=0;i--) // i is a reverse contact sample.
            {
                Station s=line[i]; // Current original station.
                if(s.Basalt || (i+1<line.Count && line[i+1].Basalt))contact=s.Along;
                if(s.Basalt)continue;
                s.Contact=Min(s.Contact,contact-s.Along);
                s.OriginalEdge=s.Contact<.01f;
            }

            var refined=new List<Station>(); // Resampled mainland profiles.
            int extra=96000; // Independent inserted profile seed.
            int serial=35000; // Independent mainland slab identifier.
            int last=line.Count-1; // Last original profile index.

            for(int i=0;i<last;) // i is a retained run origin.
            {
                Station first=line[i]; // Original straight-run origin.
                if(first.Basalt || line[i+1].Basalt)
                {
                    refined.Add(first);
                    i++;
                    continue;
                }
                int end=i+1; // Original straight-run endpoint.
                while(end<last && line[end].Segment==first.Segment &&
                      !line[end+1].Basalt)end++;
                Station finish=line[end]; // Shared terminal profile.
                float length=finish.Along-first.Along; // Straight run length, m.
                if(length<9)
                {
                    for(int k=i;k<end;k++)refined.Add(line[k]); // k is an original short-run station.
                    i=end;
                    continue;
                }

                V tangent=Unit(finish.Edge-first.Edge,X); // Straight shore tangent.
                V inward=V.Cross(Y,tangent); // Perpendicular landward unit vector.
                float leftShift=V.Dot(first.Near-first.Edge,tangent); // First miter offset, m.
                float rightShift=V.Dot(finish.Near-finish.Edge,tangent); // Last miter offset, m.
                bool straighten=length>2.15f*(Abs(leftShift)+Abs(rightShift))+8; // Guide clearance flag.
                var marks=new List<float>{0,length}; // Required run subdivision coordinates, m.

                // d is the local feature coordinate, m.
                void Mark(float d)
                {
                    if(d>1.2f && d<length-1.2f)marks.Add(d);
                }

                for(int k=0;k<number;k++) // k is an inlet plan.
                {
                    float a=start[k]-first.Along; // First entrance coordinate, m.
                    float b=a+plans[k,2]; // Second entrance coordinate, m.
                    if(b<=0 || a>=length)continue;
                    float l=8.4f+3.6f*H(k+1,2300); // First flank length, m.
                    float r=8.6f+3.4f*H(k+1,2301); // Second flank length, m.
                    int nl=MaxI(3,(int)Round(l/2.55f)); // First flank interval count.
                    int nr=MaxI(3,(int)Round(r/2.55f)); // Second flank interval count.
                    for(int j=0;j<=nl;j++)Mark(a+l*j/nl); // j is a first flank sample.
                    for(int j=0;j<=nr;j++)Mark(b-r*j/nr); // j is a second flank sample.
                }
                for(int g=0;g<axes.Length;g++) // g is a principal gully.
                {
                    float at=axes[g]-first.Along; // Local gully axis, m.
                    if(at<0 || at>length)continue;
                    for(int j=0;j<offsets.Length;j++)Mark(at+offsets[j]); // j is a gully sample.
                    if(g==2)
                    {
                        Mark(at+19.6f);
                        Mark(at+21.2f);
                        Mark(at+23);
                        Mark(at+25.4f);
                    }
                }
                marks.Sort();
                var controls=new List<float>{0}; // Separated feature coordinates, m.
                for(int k=1;k<marks.Count-1;k++) // k is a possible control.
                {
                    float d=marks[k]; // Candidate run coordinate, m.
                    if(d-controls[controls.Count-1]>1.08f && length-d>1.08f)
                        controls.Add(d);
                }
                controls.Add(length);
                var cuts=new List<float>{0}; // Local slab break coordinates, m.
                for(int k=0;k+1<controls.Count;k++) // k is a feature interval.
                {
                    float a=controls[k],b=controls[k+1]; // Required interval endpoints, m.
                    float e=ChartedWater.EN(first.Edge+tangent*((a+b)*.5f)).X; // Mean easting, m.
                    float pitch=e>=60 && e<=1770?6.28f:13.6f; // Preferred block width, m.
                    int count=MaxI(1,(int)Round((b-a)/pitch)); // Slabs in the interval.
                    float span=(b-a)/count; // Mean slab width, m.
                    for(int j=1;j<=count;j++) // j is an interval subdivision.
                    {
                        float shift=j==count?0:Min(.83f,.13f*span)*
                                    R(serial+cuts.Count,2711); // Joint irregularity, m.
                        cuts.Add(j==count?b:a+j*span+shift);
                    }
                }

                int slabs=cuts.Count-1; // Number of actual rock slabs.
                var half=new float[slabs+1]; // Bank half-separations, m.
                for(int k=1;k<slabs;k++) // k is an internal joint.
                {
                    float space=Min(cuts[k]-cuts[k-1],cuts[k+1]-cuts[k]); // Local clearance, m.
                    half[k]=Min(.14f*space,.115f+.13f*H(serial+k,2712));
                }
                int cursor=i; // Original interpolation interval index.

                // d is the local run coordinate, m. slab is the block index.
                // joint identifies a shared break, or zero at a run end.
                // original is a retained profile, or null for a new station.
                void AddProfile(float d,int slab,int joint,Station original)
                {
                    float q=first.Along+d; // Absolute shore coordinate, m.
                    while(cursor+1<end && line[cursor+1].Along<q)cursor++;
                    Station a=line[cursor],b=line[cursor+1]; // Original interpolation endpoints.
                    float t=Sat((q-a.Along)/Max(.001f,b.Along-a.Along)); // Interpolation fraction.
                    float u=d/length; // Relative straight-run coordinate.
                    Station s=original; // Destination profile.
                    if(s==null)
                    {
                        V edge=V.Lerp(first.Edge,finish.Edge,u); // Chart edge, m.
                        V near=V.Lerp(first.Near,finish.Near,u); // Original guide, m.
                        if(straighten)
                        {
                            float l=Max(0,Abs(leftShift)-.46f*d); // Remaining first miter, m.
                            float r=Max(0,Abs(rightShift)-.46f*(length-d)); // Remaining last miter, m.
                            float shear=(leftShift<0?-l:l)+(rightShift<0?-r:r); // Tangential offset, m.
                            near=edge+inward*Shoulder+tangent*shear;
                        }
                        s=new Station{
                            Edge=edge,Near=near,Far=V.Lerp(first.Far,finish.Far,u),
                            In=(near-edge)/Shoulder,Along=q,D=first.D+d,
                            Width=first.Width,Segment=first.Segment,Seed=extra++,
                            Wall=1,Contact=Mix(a.Contact,b.Contact,t)
                        };
                        DescribeWarm(s);
                        s.Crown=Mix(a.Crown,b.Crown,t);
                        s.Fringe=Mix(a.Fringe,b.Fringe,t);
                        s.RimDepth=Mix(a.RimDepth,b.RimDepth,t);
                        s.BackDepth=Mix(a.BackDepth,b.BackDepth,t);
                    }
                    if(!s.OriginalEdge)
                    {
                        int id=serial+slab; // Persistent local slab identifier.
                        s.Slab=id;
                        s.Hollow=id;
                        s.JointId=joint==0?0:serial+joint;
                        s.JointQ=joint==0?q:first.Along+cuts[joint];
                        s.Step=.31f*R(id,2713);
                        s.Relief=1.24f*Field(q/17.6f,2714)+.52f*Field(q/8.4f,2715);
                        s.GuideRate=V.Zero;
                    }
                    refined.Add(s);
                }

                AddProfile(0,0,0,first);
                for(int k=0;k<slabs;k++) // k is an independent upright slab.
                {
                    if(k>0)AddProfile(cuts[k]+half[k],k,k,null);
                    if(k+1<slabs)AddProfile(cuts[k+1]-half[k+1],k,k+1,null);
                }
                if(!finish.OriginalEdge)
                {
                    finish.Slab=serial+slabs-1;
                    finish.Hollow=finish.Slab;
                    finish.JointId=0;
                    finish.Step=.31f*R(finish.Slab,2713);
                    finish.Relief=1.24f*Field(finish.Along/17.6f,2714);
                }
                serial+=slabs+17;
                i=end;
            }
            refined.Add(line[last]);
            line.Clear();
            line.AddRange(refined);

            for(int i=0;i<line.Count;i++) // i is a final mainland station.
            {
                Station s=line[i]; // Current shore profile.
                if(s.Basalt || s.OriginalEdge)continue;
                float q=s.Along; // Shore chainage, m.
                float margin=Ease(5,18,s.Contact); // Geological transition weight.
                float bay=0; // Local bay penetration, m.
                float shelter=0; // Enclosed back-wall coverage.
                float guide=0; // Smoothed shoulder displacement, m.
                float nose=0; // Headland crown gain, m.
                for(int k=0;k<number;k++) // k is a large inlet.
                {
                    float x=q-start[k],width=plans[k,2]; // Bay coordinate and frontage, m.
                    if(x< -39 || x>width+39)continue;
                    float depth=plans[k,3]; // Designed penetration, m.
                    float d=InletDepth(q,start[k],width,depth,k+1); // Local retreat, m.
                    bay=Max(bay,d);
                    float inside=Min(x,width-x); // Distance inside the entrance, m.
                    float cover=Ease(-19,16,inside); // Broad inland coverage.
                    guide=Max(guide,depth*cover);
                    shelter=Max(shelter,Sat(d/depth));
                    float high=5.4f+5.9f*H(k+1,2720); // Headland rise, m.
                    float head=1-Ease(8,35,Max(0,-inside)); // Headland proximity.
                    nose=Max(nose,high*head*(1-Ease(0,12,inside)));
                    if(x>=0 && x<=width &&
                       (x<12.3f || width-x<12.5f))s.Flank=true;
                }

                bay*=margin;
                guide*=margin;
                s.Inset=bay;
                s.Recess=shelter*margin;
                s.Nose=nose*margin;
                s.GuideMove=guide;
                for(int g=0;g<axes.Length;g++) // g is a named principal gully.
                {
                    float d=q-axes[g]; // Cross-gully coordinate, m.
                    if(Abs(d)>28)continue;
                    s.Gorge=d;
                    s.GorgeWidth=widths[g];
                    s.GorgeDepth=depths[g]*margin;
                    s.GorgeDrop=drops[g]*margin;
                    if(g==2)
                    {
                        float branch=Abs(d-18.8f); // Distance from tributary centre, m.
                        s.Tributary=8.1f*(1-Ease(1.3f,5.9f,branch));
                    }
                }

                float notch=1-Ease(2.7f,14.5f,Abs(s.Gorge)); // Broad notch coverage.
                float incision=s.GorgeDrop*notch; // Crest erosion, m.
                incision+=.43f*s.Tributary;
                if(notch>0)incision+=notch*1.36f*CoastField(s,3.1f,2721);
                float toeCut=SoundCleft(s,0); // Gully foot incision, m.
                float rimCut=SoundCleft(s,1); // Gully head incision, m.
                float upperMove=Max(guide,bay+rimCut-13); // Required shoulder retreat, m.
                V axis=Unit(s.In,-Z); // Original profile direction.
                V inland=Unit(s.Far-s.Near,axis); // Original upland direction.
                float oldRun=Max(3.3f,s.BackDepth-s.RimDepth); // Turf run, m.
                s.Near+=axis*upperMove;
                s.Far+=inland*(.46f*guide);
                s.In=(s.Near-s.Edge)/Shoulder;
                float room=Flat(s.Near-s.Edge).Length()-1.16f; // Available horizontal run, m.
                float root=1.77f+.44f*CoastField(s,6.7f,2722)+
                           .33f*CoastField(s,15.2f,2723); // Dry headland root, m.
                float rim=6.91f+1.38f*CoastField(s,26.8f,2724)+
                          .77f*CoastField(s,9.4f,2725); // Rock retreat, m.
                float rise=s.Nose-2.7f*s.Recess-incision; // Net local crown change, m.
                s.Crown=Max(24,s.Crown+rise);
                s.RimDepth=Min(room-2.6f,bay+rim+rimCut);
                s.BackDepth=Min(room,s.RimDepth+oldRun);
                s.Fringe=Min(s.Crown*.27f,Min(s.Fringe+.88f*s.Recess,
                             Max(2.2f,.98f*(s.BackDepth-s.RimDepth))));
                s.Set=Min(room-1,bay+root+toeCut)/Max(.01f,s.In.Length());
                s.FanWeight=s.GorgeDepth>0?
                    1-Ease(.05f,1.08f,Abs(s.Gorge)/Max(1,s.GorgeWidth)):0;
                s.FanWidth=s.FanWeight*(8.1f+.52f*s.GorgeDepth);
                s.Fan=s.FanWeight*(5.2f+.14f*s.GorgeDepth);
                s.Cut=Max(.38f*s.Cut,Max(s.FanWeight,.11f*s.Tributary));
            }
        }

        // s is a warm profile. Result is signed turf descent, m.
        static float TurfReach(Station s)
        {
            float a=CoastField(s,3.15f,2340); // Short grass field.
            float b=CoastField(s,6.8f,2341); // Broad soil pocket field.
            float field=.77f*a+.56f*b; // Combined turf field.
            float tongue=Ease(.02f,.79f,field); // Hanging grass coverage.
            float bare=Ease(.07f,.74f,-field); // Bare crest coverage.
            float damp=Max(s.Recess,s.FanWeight); // Sheltered soil coverage.
            return .13f+(4.53f+2.35f*damp)*tongue+
                   1.18f*damp-3.67f*bare;
        }

        // s is a warm station. Builds the shared wet edge and scree ground.
        static void BrokenBeach(Station s)
        {
            if(s.OriginalEdge)
            {
                s.Beach=s.FanWeight>0?new[]{s.Toe,s.Apron,s.Foot}:new[]{s.Toe};
                return;
            }
            float q=s.Along; // Shore chainage, m.
            float phase=.53f+.44f*CoastField(s,5.3f,2342)+
                        .34f*CoastField(s,9.7f,2343); // Wave exposure field.
            float stain=.1f+2.3f*Ease(.09f,.91f,phase+.38f*R(s.Seed,2349)); // Wet upper elevation, m.
            if(s.Island)
            {
                float change=stain-s.Toe.Y; // Wet boundary adjustment, m.
                s.Toe+=Y*change;
                s.Foot+=Y*change;
                s.Apron+=Y*change;
                if(s.FanWeight<=0)
                {
                    s.Foot=s.Toe;
                    s.Apron=s.Toe;
                    s.Beach=new[]{s.Toe};
                    return;
                }
                float reach=Flat(s.Foot-s.Toe).Length(); // Original fan run, m.
                float rise=Max(.02f,s.Foot.Y-s.Toe.Y); // Original fan rise, m.
                int parts=MaxI(2,(int)Ceiling(reach/2.45f)); // Rounded fan intervals.
                var profile=new V[parts+1]; // Shared island fan samples, m.
                profile[0]=s.Toe;
                profile[parts]=s.Foot;
                for(int j=1;j<parts;j++) // j is an interior fan sample.
                {
                    float t=(float)j/parts; // Fraction up the scree.
                    V p=V.Lerp(s.Toe,s.Foot,t); // Linear fan sample, m.
                    float bulge=Sin(PI*t)*(.19f*rise+.31f*s.FanWeight); // Convexity, m.
                    float grit=.32f*LandNoise(q/3.2f,t*reach/2.6f,2731); // Scree roughness, m.
                    p.Y+=bulge+Sin(PI*t)*grit;
                    profile[j]=p;
                }
                s.Beach=profile;
                s.Apron=profile[parts/2];
                return;
            }

            float beach=Ease(.2f,3.9f,s.Inset); // Beach coverage.
            float front=.53f+.64f*H(s.Seed,2344); // Exposed beach edge elevation, m.
            float toe=Mix(stain,front,beach); // Wet termination elevation, m.
            float nose=.08f+.39f*H(s.Seed,2345); // Setback of the wet edge from the wall that stops boats, m.
            float root=s.Set*Max(.01f,s.In.Length()); // Wall setback, m.
            float lift=2.18f+1.07f*H(s.Seed,2346)+
                       .41f*CoastField(s,4.7f,2347); // Ordinary beach head elevation, m.
            float baseY=Mix(toe+.13f+.56f*H(s.Seed,2348),
                            Max(2.05f,lift),beach); // Unbroken foot elevation, m.
            baseY=Max(toe+.08f,baseY+s.Fan);
            s.Wet=s.RockPoint(0);
            s.Toe=s.RockPoint(Min(nose,root*.5f))+Y*toe;
            s.Foot=s.RockPoint(root)+Y*baseY;
            float width=Flat(s.Foot-s.Toe).Length(); // Dry ground run, m.
            float spacing=s.FanWeight>.08f?3.55f:6.35f; // Cross-shore sampling pitch, m.
            int count=MaxI(1,(int)Ceiling(width/spacing)); // Beach interval count.
            var row=new V[count+1]; // Shared dry ground profile, m.
            row[0]=s.Toe;
            row[count]=s.Foot;
            for(int j=1;j<count;j++) // j is a dry ground sample.
            {
                float t=(j+.11f*R(s.Seed,2350+j))/count; // Cross-shore fraction.
                V p=V.Lerp(s.Toe,s.Foot,t); // Undisturbed beach point, m.
                float grit=.36f*R(s.Seed,2370+j)+
                           .31f*LandNoise(q/4.7f,width*t/3.1f,2390); // Vertical noise, m.
                float apron=Sat(s.FanWidth/Max(1,width)); // Fraction occupied by scree.
                float slope=Sat((t-1+apron)/Max(.01f,apron)); // Local ascent fraction.
                float heap=s.Fan*(slope-t+.16f*Sin(PI*slope)); // Rounded scree rise, m.
                p.Y=Max(.48f,p.Y+Sin(PI*t)*grit+heap);
                row[j]=p;
            }
            s.Beach=row;
            s.Apron=count>1?row[count/2]:s.Toe;
        }

        // s is a warm station. Rebuilds its actual exposed rock surface.
        static void BreakWarmRock(Station s)
        {
            BrokenBeach(s);
            if(s.OriginalEdge)
            {
                s.RimRow=17;
                s.Rank=new int[18];
                return;
            }

            const int guard=33; // Shared last bare rock row index.
            const int head=34; // Shared rock and turf contact index.
            const int top=35; // Shared inland crown index.
            int id=s.Slab; // Persistent slab identifier.
            int blocks=MaxI(3,MinI(5,s.Blocks)); // Actual vertical block count.
            float bottom=s.Foot.Y; // Foot elevation, m.
            float root=Flat(s.Foot-s.Edge).Length(); // Physical root setback, m.
            float room=Flat(s.Near-s.Edge).Length()-1.03f; // Safe inland limit, m.
            float turf=TurfReach(s); // Signed grass descent, m.
            float relief=1.26f*CoastField(s,4.4f,2760)+
                         .71f*CoastField(s,8.3f,2761); // Rock rim roughness, m.
            float rim=Max(bottom+10.2f,Min(s.Crown-1.12f,
                      s.Crown-s.Fringe+relief)); // Actual rock rim elevation, m.
            float rise=rim-bottom; // Total rock exposure, m.
            float over=.19f+.45f*Ease(.4f,3.8f,turf); // Sod projection, m.
            float rimD=Max(.22f,Min(room-.83f,s.RimDepth+
                       .43f*CoastField(s,3.4f,2393)-over)); // Rim setback, m.
            float backD=Min(room,Max(rimD+.81f,s.BackDepth)); // Crown setback, m.
            float fine=Min(6.87f,bottom+.22f*rise); // Fine detail ceiling, m.
            fine=Max(bottom+.42f,fine);
            float end=Max(fine+.52f*rise,rim-Min(.19f*rise,
                      Max(3.5f,Min(7.1f,turf+1.42f)))); // Upper block termination, m.
            end=Min(rim-.69f,end);
            float height=end-fine; // Total stepped block height, m.
            float lower=Channel(s,0,false); // Original island lower incision, m.
            float upper=Channel(s,1,false); // Original island upper incision, m.
            var level=new float[blocks+1]; // Slab boundary elevations, m.
            level[0]=fine;
            level[blocks]=end;

            float average=height/blocks; // Mean block height, m.
            float minimum=Min(5.25f,.74f*average); // Minimum block height, m.
            float maximum=Max(17.7f,1.12f*average); // Maximum block height, m.
            for(int k=1;k<blocks;k++) // k is a block boundary.
            {
                float shift=.29f*average*R(id,2763+k)+
                            .84f*CoastField(s,8.1f,2770+k)+
                            .19f*average*R(s.Seed,2775+k); // Broken boundary shift, m.
                float desired=fine+height*k/blocks+shift; // Nominal break elevation, m.
                float low=Max(level[k-1]+minimum,end-(blocks-k)*maximum); // Lower limit, m.
                float high=Min(level[k-1]+maximum,end-(blocks-k)*minimum); // Upper limit, m.
                level[k]=Max(low,Min(high,desired));
            }

            var rows=new Sample[top+1]; // Ordered shared wall and crest vertices.
            var rank=new int[guard+1]; // Retention priority per upright vertex.
            var keep=new bool[guard+1]; // Current upright topology.
            for(int j=0;j<=guard;j++) // j is a potential upright row.
            {
                rank[j]=12;
                keep[j]=true;
            }
            rows[0]=WarmSample(s,s.Foot,0,0,s.FanWeight,bottom);
            rows[0].Sod=-1;
            rows[0].Fresh=-1;
            rank[0]=0;

            // y is the elevation, m. Result is the local unfractured setback, m.
            float Datum(float y)
            {
                float u=Sat((y-bottom)/rise); // Height fraction.
                float d=Mix(root,rimD,u); // Linear profile setback, m.
                if(s.Island)
                {
                    float original=s.Set*Max(.01f,s.In.Length()); // Drainage root setback, m.
                    float approach=Ease(0,.19f,u); // Root emergence fraction.
                    d=Mix(root,Mix(Max(root+.23f,original),rimD,u),approach);
                    float channel=Channel(s,u,false); // Moving island channel depth, m.
                    float branch=Channel(s,u,true)*Ease(.39f,.91f,u); // Tributary depth, m.
                    d+=Sin(PI*u)*(.63f*(channel-Mix(lower,upper,u))+
                                  .39f*(branch-s.Chute*u));
                }
                else
                {
                    float cut=SoundCleft(s,u); // Moving principal incision, m.
                    d+=cut-Mix(SoundCleft(s,0),SoundCleft(s,1),u);
                }
                return d;
            }

            // j is a row index. y,d are elevation and setback, m.
            // shade is recessed coverage. priority is the retention tier.
            void Put(int j,float y,float d,float shade,int priority)
            {
                float u=Sat((y-bottom)/rise); // Relative exposure.
                float depth=Max(.075f,Min(room-.13f,d)); // Confined physical setback, m.
                V p=s.RockPoint(depth)+Y*y; // Vertex on the ordered profile ray, m.
                Sample v=WarmSample(s,p,u,0,shade,y); // Geological vertex.
                v.Sod=-1;
                v.Fresh=-1;
                v.LipWeight=shade;
                v.Wet=Sat(.32f*s.Recess+.62f*s.Cut+.29f*shade);
                rows[j]=v;
                if(j<=guard)rank[j]=priority;
            }

            bool close=CloseWarm(s) && root<25 && bottom<6.4f; // Fine foot eligibility.
            for(int j=1;j<=4;j++) // j is a waterline detail row.
            {
                float t=j==1?.16f:j==2?.38f:j==3?.67f:1; // Fine exposure fraction.
                float jitter=j==4?0:.037f*R(s.Seed,2780+j); // Relative height disturbance.
                float y=Mix(bottom,fine,t+jitter); // Actual elevation, m.
                float chip=(.34f+.41f*H(s.Seed,2790+j))*
                           R(s.Seed,2800+j); // Angular chip displacement, m.
                float grit=.38f*LandNoise(s.Along/1.81f,y/1.22f,2810); // Fine relief, m.
                float depth=Datum(y)+SlabOffset(s,0)*(.36f+.64f*t)+chip+grit; // Foot depth, m.
                int tier=j==4?1:close?(j==2?5:7):13; // Detail priority.
                Put(j,y,depth,.12f*Max(0,-grit),tier);
            }

            for(int k=0;k<blocks;k++) // k is an independent upright block.
            {
                int first=5+6*k; // First interior row of this block.
                int last=k==blocks-1?guard-1:first+3; // Last interior row of this block.
                float a=level[k],b=level[k+1]; // Block bounds, m.
                float gap=k==blocks-1?0:Min(.39f,(b-a)*.057f); // Vertical lip thickness, m.
                float bottomGap=k==0?0:Min(.39f,(a-level[k-1])*.057f); // Previous lip thickness, m.
                float low=a+bottomGap*.5f,high=b-gap*.5f; // Usable block bounds, m.
                float span=high-low; // Usable height, m.
                float offset=SlabOffset(s,k); // Persistent rock depth, m.
                bool pocket=s.Pocket==k && span>3.35f; // Hollow occurrence.
                float hollow=Min(5.7f,Min(.69f*span,
                             2.27f+3.18f*H(id,2820+k))); // Hollow height, m.
                float floor=low+.29f*(span-hollow)+
                            .29f*(span-hollow)*H(id,2830+k); // Hollow floor, m.
                float recess=1.37f+1.08f*H(id,2840+k); // Hollow penetration, m.
                float edge=Min(.24f,.068f*span); // Hollow return thickness, m.
                float twist=.28f*R(s.Seed,2850+k); // Persistent block edge bias, m.
                float phase=.15f*R(id,2860+k); // Block lean, m.

                for(int j=first;j<=last;j++) // j is an interior facet vertex.
                {
                    int part=j-first; // Local interior vertex index.
                    float t=(part+1f)/(last-first+2); // Interior height fraction.
                    float y=Mix(low,high,t); // Interior elevation, m.
                    float depth=0; // Additional hollow setback, m.
                    float shade=0; // Local shadow fraction.
                    int tier=part==1?8:11; // Angular facet retention priority.
                    if(pocket && part<4)
                    {
                        y=part==0?floor-edge:part==1?floor:
                          part==2?floor+hollow:floor+hollow+edge;
                        if(part==1 || part==2)
                        {
                            depth=recess;
                            shade=.76f;
                        }
                        else depth=-.13f;
                        tier=3;
                    }
                    else if(pocket)
                    {
                        float start=floor+hollow+edge; // Upper hollow return elevation, m.
                        y=Mix(start,high,(part-3f)/(last-first-2));
                    }
                    float chip=(.27f+.55f*H(s.Seed,2870+j))*
                               R(s.Seed,2910+j); // Block face chip, m.
                    if(pocket && part<4)chip*=.29f;
                    float run=Sat((y-low)/Max(.01f,span)); // Relative block height.
                    float d=Datum(y)+offset+twist+phase*(2*run-1)+
                            chip+depth; // Physical face depth, m.
                    Put(j,y,d,shade,tier);
                }

                if(k==blocks-1)continue;
                int row=first+4; // Lower ledge edge index.
                float y0=b-gap*.5f,y1=b+gap*.5f; // Opposing lip elevations, m.
                float next=SlabOffset(s,k+1); // Upper block depth, m.
                float delta=next-offset; // Signed relative step, m.
                float sign=delta<0?-1:1; // Direction of the new projection.
                float change=sign*Max(.83f,Min(2.38f,Abs(delta))); // Physical ledge depth, m.
                float rock=Datum(b)+offset+.17f*R(s.Seed,2950+k); // Lower ledge setback, m.
                Put(row,y0,rock,change<0?.55f:0,0);
                Put(row+1,y1,rock+change,change>0?.43f:0,0);
            }

            float arch=s.Arch*(2.65f+.72f*CoastField(s,7.8f,1581)); // Upper undercut, m.
            float lastOffset=SlabOffset(s,blocks-1); // Uppermost block relief, m.
            float endDepth=Datum(end)+lastOffset+arch*.71f; // Bare upper wall setback, m.
            Put(guard,end,endDepth,s.Arch*.57f,0);
            rows[guard].Sod=Min(-.16f,end-rim+turf);
            float cap=Max(.15f,Min(room-.79f,rimD+.32f*lastOffset)); // Turf contact depth, m.
            Put(head,rim,cap,0,0);
            rows[head].Sod=turf;
            V crest=s.RockPoint(Max(cap+.43f,backD))+Y*s.Crown; // Inland crown point, m.
            float vCrest=rim+V.Distance(rows[head].Point,crest); // Crest texture distance, m.
            rows[top]=WarmSample(s,crest,1,0,0,vCrest);
            rows[top].Sod=Max(.24f,turf+Max(4.2f,s.Crown-rim));
            rows[top].Fresh=-1;
            s.Head=rows[head].Point;
            s.Top=crest;
            s.Beds=rows;
            s.Keep=keep;
            s.Rank=rank;
            s.RimRow=guard;
            s.Neighbours=0;
        }

        // a,b are successive banks of one structural joint.
        // The two measured rock depths always remain independent.
        static void TerminateJoint(Station a,Station b)
        {
            if(a.JointId==0 || a.JointId!=b.JointId ||
               a.OriginalEdge || b.OriginalEdge || a.Slab==b.Slab)return;
            a.Mate=b;
            b.Mate=a;
        }

        // p is a buried block centre, m. t,f are horizontal unit axes.
        // size is nominal radius, m. seed selects variation. mat is a rock key.
        void FallenStone(V p,V t,V f,float size,int seed,string mat)
        {
            float angle=.59f*R(seed,2660); // Plan rotation, radians.
            V a=t*Cos(angle)+f*Sin(angle); // Long horizontal unit axis.
            V b=f*Cos(angle)-t*Sin(angle); // Short horizontal unit axis.
            float w=size*(.79f+.19f*H(seed,2661)); // Long radius, m.
            float d=size*(.49f+.29f*H(seed,2662)); // Short radius, m.
            float h=size*(.79f+1.03f*H(seed,2663)); // Exposed height, m.
            float burial=.64f*size; // Root penetration, m.
            V basePoint=p-Y*burial; // Buried centre, m.
            V l=basePoint-a*w-b*d*.73f; // First base corner, m.
            V r=basePoint+a*w*.83f-b*d; // Second base corner, m.
            V u=basePoint+a*w+b*d*.72f; // Third base corner, m.
            V v=basePoint-a*w*.71f+b*d; // Fourth base corner, m.
            V c=p-a*w*.61f+b*d*.17f+Y*h; // First ridge endpoint, m.
            V e=p+a*w*.62f-b*d*.19f+Y*(h*(.53f+.39f*H(seed,2664))); // Second ridge endpoint, m.
            V inside=(l+r+u+v+c+e)/6; // Interior reference point, m.

            // x,y,z are block corners, m.
            void Side(V x,V y,V z)
            {
                V outward=(x+y+z)/3-inside; // Outward face reference, m.
                Tri(mat,x,y,z,outward);
            }

            Side(l,r,e);
            Side(l,e,c);
            Side(r,u,e);
            Side(u,v,c);
            Side(u,c,e);
            Side(v,l,c);
            Side(l,v,u);
            Side(l,u,r);
        }

        // s is a beach profile. t is the cross-shore fraction.
        static V BeachPoint(Station s,float t)
        {
            V[] row=s.Beach; // Shared ground vertices, m.
            if(row.Length==1)return row[0];
            float q=Sat(t)*(row.Length-1); // Fractional beach index.
            int i=MinI(row.Length-2,(int)Floor(q)); // Lower beach index.
            return V.Lerp(row[i],row[i+1],q-i);
        }

        // s is a wall station. j is a retained upright vertex index.
        // Result is its incremental strip cost, triangles.
        static int WarmRowCost(Station s,int j)
        {
            return s.Neighbours;
        }

        // s is a wall station. j is a potential upright vertex index.
        // Result is the retention tier, lower values first.
        static int RockPriority(Station s,int j)
        {
            if(s.OriginalEdge || j==s.RimRow)return 0;
            return s.Rank[j];
        }

        // source is the original station list.
        // Save the original mainland neighbours used by cold terrain normals.
        static void ColdNeighbours(List<Station> source)
        {
            var old=new List<Station>(); // Original mainland station sequence.
            int last=source.Count-1; // Terminal source index.
            int extra=40000; // Original inserted station seed.
            for(int i=0;i<last;) // i is a retained source station.
            {
                Station first=source[i]; // Start of a straight run.
                if(first.Basalt || source[i+1].Basalt)
                {
                    old.Add(first);
                    i++;
                    continue;
                }
                int end=i+1; // End of the original warm run.
                while(end<last && source[end].Segment==first.Segment &&
                      !source[end+1].Basalt)end++;
                Station finish=source[end]; // Original terminal station.
                float length=V.Distance(first.Edge,finish.Edge); // Run length, m.
                V mid=ChartedWater.EN((first.Edge+finish.Edge)*.5f); // Chart midpoint, m.
                float spacing=mid.X>=410 && mid.X<=1770?2.54f:4.72f; // Original spacing, m.
                int count=MaxI(1,(int)Ceiling(length/spacing)); // Original interval count.
                old.Add(first);
                for(int j=1;j<count;j++) // j is an original inserted station.
                {
                    float u=(j+.083f*R(extra,1561))/count; // Original run fraction.
                    V edge=V.Lerp(first.Edge,finish.Edge,u); // Original shore point, m.
                    V near=V.Lerp(first.Near,finish.Near,u); // Original shoulder point, m.
                    var s=new Station{
                        Edge=edge,Near=near,Far=V.Lerp(first.Far,finish.Far,u),
                        In=(near-edge)/Shoulder,Along=first.Along+length*u,
                        D=first.D+length*u,Width=first.Width,Seed=extra++,
                        Segment=first.Segment,Wall=1
                    }; // Original warm profile.
                    DescribeWarm(s);
                    old.Add(s);
                }
                i=end;
            }
            old.Add(source[last]);
            var anchors=new List<int>{0}; // Original inland anchor indices.
            for(int i=0;i<old.Count-1;) // i is an original anchor.
            {
                Station s=old[i]; // Anchor profile.
                float e=ChartedWater.EN(s.Edge).X; // Chart easting, m.
                int stride=s.Low?2:s.Bay>.48f?4:s.Basalt?6:
                           e>=410 && e<=1770?9:7; // Original coarsening stride.
                int k=MinI(old.Count-1,i+stride); // Proposed next anchor.
                for(int j=i+1;j<k;j++) // j is an intervening profile.
                {
                    if(old[j].Segment!=s.Segment || old[j].Low!=s.Low ||
                       old[j].Basalt!=s.Basalt)
                    {
                        k=j;
                        break;
                    }
                }
                anchors.Add(k);
                i=k;
            }

            // at is an original warm anchor index.
            // Reconstruct its shoulder and inland samples with the old arithmetic.
            V[] Original(int at)
            {
                Station s=old[at]; // Original warm anchor.
                float sum=0,weight=0; // Weighted elevation, m, and total weight.
                for(int j=-4;j<=4;j++) // j is a smoothing neighbour offset.
                {
                    int k=at+j; // Candidate profile index.
                    if(k<0 || k>=old.Count || old[k].Basalt)continue;
                    float d=V.Distance(s.Edge,old[k].Edge); // Shore separation, m.
                    float w=1-Ease(0,10.5f,d); // Original smoothing weight.
                    sum+=w*old[k].Crown;
                    weight+=w;
                }
                float crown=Mix(s.Crown,sum/Max(.01f,weight),.69f); // Original crest, m.
                float fringe=Min(s.Fringe,.285f*crown); // Original turf rise, m.
                float root=s.Set*Max(.01f,s.In.Length()); // Root depth, m.
                float wear=CoastField(s,5.3f,1751); // Short wet edge field.
                float wash=CoastField(s,11.7f,1752); // Broad wet edge field.
                float wetH=Max(.5f,Min(1.5f,.97f+.29f*wear+
                           .18f*wash+.24f*R(s.Seed,1755))); // Wet height, m.
                float bench=s.Fall*(.29f+.96f*H(s.Seed,1757)); // Original bench rise, m.
                float bottom=wetH+.12f+bench+s.Fan; // Original foot elevation, m.
                float rise=Max(4,crown-fringe-bottom); // Original bare exposure, m.
                V foot=s.At(s.Set)+Y*bottom; // Original wall foot, m.
                root=Flat(foot-s.Edge).Length();
                float room=Flat(s.Near-s.Edge).Length()-1.05f; // Original depth limit, m.
                float retreat=Max(3.25f,Min(8.35f,.102f*rise+
                              .83f*CoastField(s,31,1572)+.89f)); // Original retreat, m.
                float change=Max(-2.2f,Min(2.2f,.49f*(Channel(s,1,false)-
                             Channel(s,0,false))+.32f*s.Chute)); // Gully shift, m.
                float rimD=root+Max(3,Min(9,retreat+change)); // Original rim depth, m.
                float grade=Tan((39.1f+6.1f*CoastField(s,19,1573)+
                            2.9f*CoastField(s,7.3f,1574))*PI/180); // Turf gradient, m/m.
                float run=fringe/Max(.58f,grade); // Turf run, m.
                rimD=Min(rimD,room-2.2f);
                float backD=Min(room,rimD+run); // Original crest depth, m.
                float edge=Max(.12f,Min(room-.39f,
                           rimD+.39f*CoastField(s,5.1f,1582))); // Actual rim depth, m.
                V head=s.RockPoint(edge)+Y*(crown-fringe); // Original rim point, m.
                float edgeD=Flat(head-s.Edge).Length(); // Physical rim depth, m.
                backD=Min(room,Max(edgeD+.24f,backD));
                V top=s.RockPoint(Mix(edgeD,backD,1))+Y*Mix(crown-fringe,crown,1); // Crest, m.
                float distance=Flat(s.Near-top).Length(); // Shoulder run, m.
                float desired=Max(.72f,(MainlandHigh(s.Near)-crown)*.58f); // Target rise, m.
                V start=s.Near+Y*(crown+Min(distance*.62f,desired)); // Shoulder, m.
                var result=new V[9]; // Original inland profile, m.
                result[0]=start;
                for(int j=1;j<=8;j++) // j is an original inland row.
                    result[j]=InlandPoint(s,(float)j/8,start.Y);
                return result;
            }

            for(int i=0;i<anchors.Count;i++) // i is an original inland anchor.
            {
                Station s=old[anchors[i]]; // Original terrain station.
                if(!s.Basalt)continue;
                if(i>0 && !old[anchors[i-1]].Basalt)
                    s.OldLeft=Original(anchors[i-1]);
                if(i+1<anchors.Count && !old[anchors[i+1]].Basalt)
                    s.OldRight=Original(anchors[i+1]);
            }
        }

        // s is a rock profile. band is a local fracture course index.
        static bool HasPocket(Station s,int band)
        {
            int id=s.Slab; // Individual slab identifier.
            int first=(int)(4*H(id,2320)); // Principal broken course.
            int second=(first+2+(H(id,2321)>.73f?1:0))%4; // Secondary course.
            return band==first || (band==second && H(id,2322)>.63f);
        }

        // s is a profile. y is elevation, m. u is relative exposed height.
        static float JointSlip(Station s,float y,float u)
        {
            if(s.JointId==0 || u<=0 || u>=1)return 0;
            int id=s.JointId; // Shared fracture variation index.
            float at=.25f+.45f*H(id,2330); // Relative fracture deflection height.
            float offset=1.05f+1.27f*H(id,2331); // Horizontal change at a ledge, m.
            float sign=H(id,2332)>.5f?1:-1; // Lateral displacement sign.
            float turn=Ease(at-.033f,at+.046f,u); // Ledge deflection fraction.
            float bend=.31f*Sin(.31f*y+id)+.19f*Sin(.59f*y+id*.43f); // Joint wander, m.
            float limit=s.Island?.82f:1; // Island displacement attenuation.
            return limit*Sin(PI*u)*(sign*offset*(turn-.5f)+bend);
        }

        // s is a shared profile. d is physical inward distance, m.
        // slip is alongshore displacement, m. y is elevation, m.
        static V FracturePoint(Station s,float d,float slip,float y)
        {
            V axis=Unit(s.In,-Z); // Physical inward unit direction.
            V guide=Unit(axis+s.GuideRate*slip/Max(.1f,s.In.Length()),axis); // Offset guide.
            return s.Edge+s.Tangent*slip+guide*d+Y*y;
        }

        struct WarmPair
        {
            internal Station Left,Right; // Shared wall interval endpoints.
        }
        readonly List<WarmPair> warmPairs=new List<WarmPair>(); // Deferred upright wall strips.

        // a,b,c are ordered upper rock or grass samples.
        void WarmGrass(Sample a,Sample b,Sample c)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Geometric normal.
            if(n.Y<-.32f)
            {
                T(Ravine,a.Point,b.Point,c.Point,V.Zero,
                  StoneUV(a.Point,n,Ravine),StoneUV(b.Point,n,Ravine),
                  StoneUV(c.Point,n,Ravine),n,n,n);
                return;
            }
            if(a.Sod<=0 && b.Sod<=0 && c.Sod<=0)
            {
                Skin(Brown,a,b,c,false);
                return;
            }
            Ground(Brown,Grass,a,b,c,false);
        }

        // a,b are adjacent warm coastline profiles.
        void RockFoot(Station a,Station b)
        {
            if(a.Island)
            {
                TuffFooting(a);
                TuffFooting(b);
            }
            V t=Unit(b.Edge-a.Edge,X); // Alongshore unit vector.
            V f=V.Cross(t,Y); // Seaward unit vector.
            V l=a.Edge+Y*Bed,r=b.Edge+Y*Bed; // Submerged shoreline endpoints, m.
            float length=V.Distance(a.Edge,b.Edge); // Chart interval length, m.
            float mid=a.Along+.5f*length; // Interval centre chainage, m.
            float beach=Max(a.Inset,b.Inset); // Local bay penetration, m.
            float fan=Max(a.FanWeight,b.FanWeight); // Scree coverage.
            Q(Tide,l,r,b.Wet,a.Wet,f);
            string wet=beach>.8f && Field(mid/5.7f,2670)>.03f ||
                       a.Island && Field(mid/6.3f,2669)>.21f?Ravine:Tide; // Wet mineral key.
            if(a.Island)TuffWet(a,b,wet,length);
            else Q(wet,a.Wet,b.Wet,b.Toe,a.Toe,V.Zero);
            V[] left=a.Beach,right=b.Beach; // Ordered shared beach profiles, m.
            int i=0,j=0; // Current profile indices.
            int na=left.Length-1,nb=right.Length-1; // Final beach row indices.

            // x,y,z are ordered ground positions, m.
            void GroundFace(V x,V y,V z)
            {
                V centre=(x+y+z)/3; // Ground triangle centre, m.
                float field=Region(centre,7.4f,2671)+
                            .31f*Region(centre,3.6f,2672); // Mineral field.
                string mat=field<-.26f?Ravine:field>.61f?Rust:Brown; // Ground mineral key.
                if(fan>.48f && field<.36f)mat=Ravine;
                Tri(mat,x,y,z,Y);
            }

            while(i<na || j<nb)
            {
                float x=i<na?(float)(i+1)/MaxI(1,na):2; // Next left ground fraction.
                float y=j<nb?(float)(j+1)/MaxI(1,nb):2; // Next right ground fraction.
                if(i<na && j<nb && Abs(x-y)<.001f)
                {
                    V p=left[i],q=right[j],u=left[i+1],v=right[j+1]; // Ground corners, m.
                    if(Diagonal(p,q,v,u))
                    {
                        GroundFace(p,q,v);
                        GroundFace(p,v,u);
                    }
                    else
                    {
                        GroundFace(p,q,u);
                        GroundFace(q,v,u);
                    }
                    i++;
                    j++;
                }
                else if(x<y)
                {
                    GroundFace(left[i],right[j],left[i+1]);
                    i++;
                }
                else
                {
                    GroundFace(left[i],right[j],right[j+1]);
                    j++;
                }
            }

            TuffFall(a,b,t,f,length,fan);
            TuffHeap(a,b,t,f,length);

            float pitch=a.Island?a.Loop/MaxI(1,(int)Ceiling(a.Loop/17.8f)):
                        17.8f; // Principal rockfall spacing, m.
            int first=(int)Floor(a.Along/pitch)-1; // First possible rockfall territory.
            int last=(int)Floor((a.Along+length)/pitch)+1; // Last possible territory.
            for(int k=first;k<=last;k++) // k is a principal rockfall territory.
            {
                int seed=unchecked(1600000+k*41+(a.Island?70000:0)); // Group variation index.
                float centre=(k+.5f)*pitch+3.08f*R(seed,2673); // Group chainage, m.
                if(centre<a.Along || centre>=a.Along+length)continue;
                float u=Sat((centre-a.Along)/Max(.001f,length)); // Alongshore fraction.
                float size=.83f+.61f*H(seed,2674); // Principal block radius, m.
                int count=3+(int)(2.9f*H(seed,2675)); // Group block count.
                V water=V.Lerp(a.Edge,b.Edge,u); // Shore anchor, m.
                V foot=V.Lerp(a.Foot,b.Foot,u); // Wall foot anchor, m.
                for(int m=0;m<count;m++) // m is a principal block.
                {
                    int id=seed+m; // Fallen block variation index.
                    float radius=Min(1.42f,m==0?size:
                                 .32f+.77f*size*H(id,2676)); // Block radius, m.
                    float side=m==0?0:(m%2==0?1:-1)*
                               (.53f+.41f*m)*size; // Alongshore offset, m.
                    V p; // Embedded block centre, m.
                    if(m<2)
                    {
                        p=water+t*side+f*(.11f+.19f*H(id,2677));
                        p.Y=-.17f*radius;
                    }
                    else if(m==2)
                        p=foot+f*(.36f*radius)-Y*(.23f*radius);
                    else
                    {
                        float v=.14f+.71f*H(id,2678); // Dry ground fraction.
                        p=V.Lerp(BeachPoint(a,v),BeachPoint(b,v),u);
                        p+=t*(side*.39f)-Y*(.31f*radius);
                    }
                    float outside=Outside(p); // Exterior distance, m.
                    float extent=1.25f*radius; // Conservative block radius, m.
                    if(outside+extent>-.02f)p-=f*(outside+extent+.02f);
                    if(Outside(p)+extent>.03f)continue;
                    string mat=m==0?Ravine:m==1?Tide:
                               H(id,2679)>.76f?Rust:Brown; // Fallen rock mineral.
                    FallenStone(p,t,f,radius,id,mat);
                }
            }

            if(length<1.02f)return;
            float supply=Ease(-.45f,.59f,Field(mid/11.3f,2680)); // Rockfall grouping.
            int fragments=(int)(.49f+1.55f*supply+2.7f*fan+
                          .8f*Ease(4,17,beach)); // Loose fragment candidates.
            for(int k=0;k<fragments;k++) // k is a rooted loose rock.
            {
                int id=unchecked(1900000+a.Seed*23+k); // Independent fragment identifier.
                float u=.08f+.84f*H(id,2681); // Alongshore fraction.
                float v=.13f+.83f*H(id,2682); // Cross-shore fraction.
                float radius=.28f+.86f*H(id,2683); // Fragment radius, m.
                V p=V.Lerp(BeachPoint(a,v),BeachPoint(b,v),u); // Ground anchor, m.
                if(k==0 && fan<.34f)p=V.Lerp(a.Foot,b.Foot,u)+f*(radius*.31f);
                p.Y-=.23f*radius;
                if(Outside(p)+1.25f*radius>.03f)continue;
                string mat=H(id,2685)>.42f?Brown:Ravine; // Fragment mineral.
                rubble.Add(new Rubble{P=p,T=t,F=f,Size=radius,Seed=id,Mat=mat});
            }

            if(beach>5 && fan<.35f && length>2 &&
               H(a.Seed,2970)<.14f)
            {
                float u=.21f+.58f*H(a.Seed,2971); // Pebble group shore fraction.
                float v=.18f+.59f*H(a.Seed,2972); // Pebble group beach fraction.
                V basePoint=V.Lerp(BeachPoint(a,v),BeachPoint(b,v),u); // Group centre, m.
                for(int k=0;k<3;k++) // k is a grouped dark pebble.
                {
                    int id=unchecked(2400000+a.Seed*13+k); // Pebble variation index.
                    float radius=.14f+.19f*H(id,2973); // Pebble radius, m.
                    V p=basePoint+t*(.57f*R(id,2974))+f*(.41f*R(id,2975)); // Pebble centre, m.
                    p.Y-=.18f*radius;
                    if(Outside(p)+1.25f*radius<=.03f)
                        FallenStone(p,t,f,radius,id,k==0?Ash:Breccia);
                }
            }

            if(fan<.13f)return;
            int blocks=1+(int)(3.4f*fan); // Most scree blocks tried.
            for(int k=0;k<blocks;k++) // k is a scree block.
            {
                int id=unchecked(2200000+a.Seed*19+k); // Fan block identifier.
                float u=.11f+.78f*H(id,2686); // Alongshore fraction.
                float v=.16f+.77f*H(id,2687); // Upslope fraction.
                float radius=.26f+1.36f*Pow(H(id,2688),1.47f); // Varied block radius, m.
                V p=V.Lerp(BeachPoint(a,v),BeachPoint(b,v),u); // Surface contact, m.
                p.Y-=radius*(.09f+.13f*H(id,2976));
                if(Outside(p)+1.25f*radius>.03f)continue;
                string mat=H(id,2689)>.75f?Rust:H(id,2977)>.29f?Brown:Ravine; // Scree mineral.
                FallenStone(p,t,f,radius,id,mat);
            }
        }

        sealed class NestBand
        {
            internal Station Left,Right; // Supporting basalt profiles.
            internal int Row; // Source ledge row.
            internal int Seed; // Deposit variation identifier.
            internal float Width; // Available ledge width, m.
            internal float Drop; // Available continuous rock height, m.
            internal float Score; // Suitability rank.
            internal V Centre; // Nesting ledge centre, m.
        }
        NestBand activeNest; // Current selected harbour staining interval.

        // line is the mainland coast. Result maps the first profile to a nesting group.
        static Dictionary<Station,NestBand> NestingGroups(List<Station> line)
        {
            var choices=new List<NestBand>(); // Candidate ledges on uninterrupted upper rock.
            var result=new Dictionary<Station,NestBand>(); // Selected ledges by first station.
            for(int i=0;i+1<line.Count;i++) // i is a harbour interval.
            {
                Station a=line[i],b=line[i+1]; // Supporting profiles.
                if(!a.Basalt || !b.Basalt || a.Low || b.Low ||
                   a.Bay<.48f || b.Bay<.48f || a.Return || b.Return ||
                   a.Cap.Length!=b.Cap.Length || a.Cave!=0 || b.Cave!=0)continue;
                V sea=Unit(V.Cross(b.Edge-a.Edge,Y),-a.In); // Shore-facing unit normal.
                int last=a.Cap.Length-2; // Visible crest row.
                for(int k=5;k<last-1;k++) // k is a possible source ledge.
                {
                    V left=a.Cap[k],right=b.Cap[k]; // Source corners, m.
                    V centre=(left+right)*.5f; // Ledge centre, m.
                    float room=Min(a.Crown-left.Y,b.Crown-right.Y); // Bare cover above, m.
                    if(room<6.2f || room>22 || Abs(left.Y-right.Y)>2.4f)continue;
                    float width=Flat(right-left).Length(); // Source width, m.
                    if(width<1.87f || width>5.2f)continue;
                    float drop=0; // Continuous available runoff height, m.
                    float exposed=1; // Lowest seaward normal component.
                    for(int j=k-1;j>=2;j--) // j is a supporting lower bed.
                    {
                        V p=a.Cap[j],q=b.Cap[j]; // Lower bed endpoints, m.
                        V u=a.Cap[j+1],v=b.Cap[j+1]; // Upper bed endpoints, m.
                        V n=Unit(V.Cross(q-p,u-p),sea); // First face normal.
                        V m=Unit(V.Cross(v-q,u-q),sea); // Second face normal.
                        float facing=Min(V.Dot(n,sea),V.Dot(m,sea)); // Face exposure.
                        if(facing<.19f || Max(Abs(n.Y),Abs(m.Y))>.82f)break;
                        exposed=Min(exposed,facing);
                        width=Min(width,Flat(q-p).Length());
                        if(width<1.78f)break;
                        drop=Min(left.Y-p.Y,right.Y-q.Y);
                        if(drop>=8.8f)break;
                    }
                    if(drop<4.35f || width<1.78f)continue;
                    int seed=a.Seed*71+k; // Stable ledge seed.
                    float score=.43f*H(seed,2240)+.32f*exposed+
                                .25f*Sat(drop/8); // Ledge suitability.
                    choices.Add(new NestBand{
                        Left=a,Right=b,Row=k,Seed=seed,Centre=centre,
                        Width=width,Drop=drop,Score=score
                    });
                }
            }

            // a,b are candidate ledges. Higher suitability comes first.
            int Compare(NestBand a,NestBand b)
            {
                int rank=b.Score.CompareTo(a.Score); // Ranked suitability.
                return rank!=0?rank:a.Seed.CompareTo(b.Seed);
            }

            choices.Sort(Compare);
            for(int pass=0;pass<2 && result.Count<15;pass++) // pass is a separation tier.
            for(int i=0;i<choices.Count && result.Count<15;i++) // i is a ledge rank.
            {
                NestBand item=choices[i]; // Candidate nesting group.
                if(result.ContainsKey(item.Left))continue;
                float spacing=pass==0?15:7; // Minimum source separation, m.
                bool accept=true; // Spatial separation flag.
                foreach(NestBand prior in result.Values) // prior is an earlier nesting group.
                    if(V.DistanceSquared(item.Centre,prior.Centre)<spacing*spacing)
                    {
                        accept=false;
                        break;
                    }
                if(accept)result.Add(item.Left,item);
            }
            return result;
        }

        // stone and cover are material keys. a,b,c are ordered surface samples.
        // hill selects smooth inland terrain shading.
        void PlainGround(string stone,string cover,Sample a,Sample b,Sample c,bool hill)
        {
            bool ga=a.Sod>0,gb=b.Sod>0,gc=c.Sod>0; // Contour membership flags.
            if(ga==gb && gb==gc)
            {
                Skin(ga?cover:stone,a,b,c,hill);
                return;
            }
            if(ga==gb)
            {
                Sample temp=a; // Cyclic rotation temporary.
                a=c;c=b;b=temp;
            }
            else if(ga==gc)
            {
                Sample temp=a; // Cyclic rotation temporary.
                a=b;b=c;c=temp;
            }
            Sample ab=Crossing(a,b),ac=Crossing(a,c); // Contour intersections.
            string one=a.Sod>0?cover:stone; // Isolated corner material.
            string two=a.Sod>0?stone:cover; // Paired corner material.
            Skin(one,a,ab,ac,hill);
            Skin(two,ab,b,c,hill);
            Skin(two,ab,c,ac,hill);
        }

        // Reserve the complete terraces from their actual lattice dimensions.
        int BenchAllowance()
        {
            int cost=0; // Conservative causeway triangle count.
            for(int i=0;i<benches.Count;i++) // i is a charted causeway.
            {
                Bench bench=benches[i]; // Causeway plan.
                float length=V.Distance(bench.A,bench.B); // Alongshore length, m.
                float width=(V.Distance(bench.A,bench.D)+
                             V.Distance(bench.B,bench.C))*.5f; // Mean bench width, m.
                int nx=MaxI(3,(int)Ceiling(length/1.09f)); // Alongshore cell count.
                int nz=MaxI(3,(int)Ceiling(width/1.02f)); // Inland cell count.
                cost+=12*nx*nz+6*nz+4*nx;
            }
            return cost;
        }

        // s is a coastal profile. The island and the navigable inner sound get full detail.
        static bool CloseWarm(Station s)
        {
            float e=ChartedWater.EN(s.Edge).X; // Chart easting, m.
            return s.Island || (e>=60 && e<=1770);
        }

        // s is a warm station. Result is an undercut envelope, fraction.
        static float WarmArch(Station s)
        {
            if(s.Island)
            {
                float a=Abs(s.Along-643)/18.7f; // South arch radius fraction.
                float b=Abs(s.Along-208)/13.6f; // North arch radius fraction.
                return 1-Ease(.48f,1,Min(a,b));
            }
            float d=V.Distance(s.Edge,P(626,68))/16.3f; // Mainland arch radius fraction.
            return 1-Ease(.44f,1,d);
        }

        // s is a warm station. band is the local fracture course index.
        static float WarmFracture(Station s,int band)
        {
            int id=s.Slab; // Slab variation index.
            int course=(band+(int)(2*H(id,2333)))/2; // Coherent vertical block index.
            float change=1.03f*R(id,2334+course); // Block relief, m.
            float step=.82f*s.Step+.34f*R(id,2338+band); // Local slab offset, m.
            float mass=s.Island?.19f*s.Relief:
                       .69f*CoastField(s,15.1f,2339); // Broad local mass relief, m.
            return mass+(s.Island?.72f:1)*(step+change);
        }

        // l,r are adjacent wall profiles. i,j are current retained row indices.
        // Result selects a left advance, a right advance, or a complete cell.
        static int WarmAdvance(Station l,Station r,int i,int j)
        {
            int a=i+1,b=j+1; // Next candidate vertex indices.
            while(a<=l.RimRow && !l.Keep[a])a++;
            while(b<=r.RimRow && !r.Keep[b])b++;
            if(a>l.RimRow)return 1;
            if(b>r.RimRow)return -1;
            if(l.Slab==r.Slab && l.RimRow==r.RimRow &&
               !l.OriginalEdge && !r.OriginalEdge)
                return a==b?0:a<b?-1:1;
            float x=l.Beds[a].Point.Y,y=r.Beds[b].Point.Y; // Next elevations, m.
            float p=l.Beds[i].Point.Y,q=r.Beds[j].Point.Y; // Current elevations, m.
            if(Abs(x-y)<.19f && Abs(p-q)<.8f)return 0;
            if(a==l.RimRow && b==r.RimRow)return 0;
            return p+x<=q+y?-1:1;
        }

        // l,r are neighbouring profiles. art is null during normal accumulation.
        static void WarmStrip(Station l,Station r,NeedleArt art)
        {
            Sample[] a=l.Beds,b=r.Beds; // Ordered wall samples.
            int i=0,j=0; // Current left and right profile indices.
            float wrap=r.Along<l.Along?l.Loop:0; // Island texture continuation, m.
            V sea=Unit(V.Cross(r.Edge-l.Edge,Y),-l.In); // Chart seaward normal.
            float q=l.Along+.5f*V.Distance(l.Edge,r.Edge); // Strip centre chainage, m.
            bool seam=l.Mate==r; // Actual structural side flag.

            // x,y,z are ordered face corners. mask identifies right profile vertices.
            void Face(ref Sample x,ref Sample y,ref Sample z,int mask)
            {
                V cross=V.Cross(y.Point-x.Point,z.Point-x.Point); // Double area vector, square m.
                if(cross.LengthSquared()<1e-12f)return;
                V n=V.Normalize(cross); // Geometric normal.
                float facing=V.Dot(n,sea); // Local seaward component.
                bool hard=seam || Abs(n.Y)>.55f || facing<.57f; // Hard edge flag.
                if(art==null)
                {
                    float weight=hard?.085f:1; // Shared shading contribution.
                    x.Normal+=cross*weight;
                    y.Normal+=cross*weight;
                    z.Normal+=cross*weight;
                    return;
                }
                Sample p=x,t=y,w=z; // Emission samples.
                if((mask&1)!=0)p.U+=wrap;
                if((mask&2)!=0)t.U+=wrap;
                if((mask&4)!=0)w.U+=wrap;
                float height=(p.Point.Y+t.Point.Y+w.Point.Y)/3; // Mean elevation, m.
                float shade=(p.LipWeight+t.LipWeight+w.LipWeight)/3; // Recess fraction.
                float cut=.5f*(l.Cut+r.Cut); // Local ravine coverage.
                int province=l.Island?2190:2200; // Mineral province identifier.
                int cell=(int)Floor(q/101); // Mineral scar territory.
                float axis=(cell+.5f)*101+23*R(cell,province); // Scar centre chainage, m.
                float width=4.2f+5.2f*H(cell,province+1); // Scar half-width, m.
                float high=Min(l.Head.Y,r.Head.Y); // Available bare height, m.
                float centre=high*(.37f+.32f*H(cell,province+2)); // Scar elevation, m.
                float radius=5.3f+6.2f*H(cell,province+3); // Scar half-height, m.
                float xScar=(q-axis+.94f*Sin(height*.43f+cell))/width; // Relative scar coordinate.
                float yScar=(height-centre+1.3f*Sin(q*.39f))/radius; // Relative scar elevation.
                float mineral=.62f*LandNoise(q/16.3f,height/23.7f,province+4)+
                              .38f*Field(q/9.1f,province+5); // Iron stain field.
                string mat=mineral>.12f?Rust:Brown; // Principal rock material.
                if(xScar*xScar+yScar*yScar<1 && height>5 && height<high-3)
                    mat=Ochre;
                if(shade>.45f || cut>.64f || n.Y<-.42f ||
                   (height<3.1f && n.Y>.48f))mat=Ravine;
                if(seam && facing<.43f && mineral<.17f)mat=Ravine;
                if(!seam && n.Y<-.83f && shade>.61f)mat=Joint;
                if(hard)
                {
                    art.T(mat,p.Point,t.Point,w.Point,V.Zero,
                          StoneUV(p.Point,n,mat),StoneUV(t.Point,n,mat),
                          StoneUV(w.Point,n,mat),n,n,n);
                }
                else art.Skin(mat,p,t,w,false);
            }

            while(i<l.RimRow || j<r.RimRow)
            {
                int ia=i+1,jb=j+1; // Next retained row indices.
                while(ia<=l.RimRow && !l.Keep[ia])ia++;
                while(jb<=r.RimRow && !r.Keep[jb])jb++;
                int step=WarmAdvance(l,r,i,j); // Ordered strip advance.
                if(step<0)
                {
                    Face(ref a[i],ref b[j],ref a[ia],2);
                    i=ia;
                }
                else if(step>0)
                {
                    Face(ref a[i],ref b[j],ref b[jb],6);
                    j=jb;
                }
                else
                {
                    if(Diagonal(a[i].Point,b[j].Point,b[jb].Point,a[ia].Point))
                    {
                        Face(ref a[i],ref b[j],ref b[jb],6);
                        Face(ref a[i],ref b[jb],ref a[ia],2);
                    }
                    else
                    {
                        Face(ref a[i],ref b[j],ref a[ia],2);
                        Face(ref b[j],ref b[jb],ref a[ia],3);
                    }
                    i=ia;
                    j=jb;
                }
            }

            if(art!=null)return;
            for(int k=0;k<2;k++) // k is an upper rock or grass interval.
            {
                int x=l.RimRow+k,y=r.RimRow+k; // Corresponding upper row indices.
                if(Diagonal(a[x].Point,b[y].Point,b[y+1].Point,a[x+1].Point))
                {
                    Accumulate(ref a[x],ref b[y],ref b[y+1]);
                    Accumulate(ref a[x],ref b[y+1],ref a[x+1]);
                }
                else
                {
                    Accumulate(ref a[x],ref b[y],ref a[x+1]);
                    Accumulate(ref b[y],ref b[y+1],ref a[x+1]);
                }
            }
        }

        struct WarmFace
        {
            internal Sample A,B,C; // Ordered warm triangle samples.
        }
        readonly List<WarmFace> warmFaces=new List<WarmFace>(); // Uncut warm wall triangles.

        // a,b,c are ordered samples. field is the current contour index.
        // last is the exclusive contour limit. emit selects drawing or counting.
        int CutWarmFace(Sample a,Sample b,Sample c,int field,int last,bool emit)
        {
            if(field>=last)
            {
                if(emit)
                {
                    V face=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Face normal.
                    float shade=(a.LipWeight+b.LipWeight+c.LipWeight)/3; // Fracture coverage.
                    string mat=face.Y<-.49f && shade>.37f?Ravine:Brown; // Exposed rock key.
                    Skin(mat,a,b,c,false);
                }
                return 1;
            }
            bool x=Boundary(a,field)>0,y=Boundary(b,field)>0,
                 z=Boundary(c,field)>0; // Contour membership flags.
            string matKey=field==0?Grass:field==1?Ochre:field==2?Rust:Ravine; // Upper material.
            if(x==y && y==z)
            {
                if(!x)return CutWarmFace(a,b,c,field+1,last,emit);
                if(emit)Skin(matKey,a,b,c,false);
                return 1;
            }
            if(x==y)(a,b,c)=(c,a,b);
            else if(x==z)(a,b,c)=(b,c,a);
            Sample ab=MineralCross(a,b,field),ac=MineralCross(a,c,field); // Shared contour points.
            if(Boundary(a,field)>0)
            {
                if(emit)Skin(matKey,a,ab,ac,false);
                return 1+CutWarmFace(ab,b,c,field+1,last,emit)+
                         CutWarmFace(ab,c,ac,field+1,last,emit);
            }
            int cost=CutWarmFace(a,ab,ac,field+1,last,emit); // Remaining rock triangles.
            if(emit)
            {
                Skin(matKey,ab,b,c,false);
                Skin(matKey,ab,c,ac,false);
            }
            return cost+2;
        }

        // edge is an ordered profile, m. steps is the target interval count.
        // Result preserves every original boundary corner.
        static V[] ContactEdge(List<V> edge,int steps)
        {
            int n=edge.Count-1; // Original boundary interval count.
            var parts=new int[n]; // Subinterval count per edge.
            var length=new float[n]; // Edge lengths, m.
            for(int i=0;i<n;i++) // i is an original edge interval.
            {
                length[i]=V.Distance(edge[i],edge[i+1]);
                parts[i]=1;
            }
            for(int k=n;k<steps;k++) // k is an additional boundary subdivision.
            {
                int best=0; // Longest remaining interval index.
                float size=-1; // Longest remaining interval, m.
                for(int i=0;i<n;i++) // i is a possible subdivision.
                {
                    float d=length[i]/parts[i]; // Current subinterval length, m.
                    if(d>size){size=d;best=i;}
                }
                parts[best]++;
            }
            var result=new V[steps+1]; // Subdivided boundary, m.
            int at=0; // Output vertex index.
            for(int i=0;i<n;i++) // i is an original edge.
            for(int j=0;j<parts[i];j++) // j is an edge subdivision.
                result[at++]=j==0?edge[i]:V.Lerp(edge[i],edge[i+1],(float)j/parts[i]);
            result[steps]=edge[n];
            return result;
        }

        // edge is a shared wall boundary, m. Result is its required subdivision count.
        static int ContactCount(List<V> edge)
        {
            int count=0; // Required interval count.
            for(int i=1;i<edge.Count;i++) // i is an edge endpoint.
                count+=MaxI(1,(int)Ceiling(V.Distance(edge[i-1],edge[i])/1.72f));
            return count;
        }
        static readonly V Summit=P(1115,580); // Island interior reference, m.

        public sealed class Piece
        {
            public string Surface; // Material key.
            public List<V> Points=new List<V>(); // Triangle positions, world m.
            public List<V> Normals=new List<V>(); // Unit shading normals.
            public List<UV> Uv=new List<UV>(); // Texture coordinates, repeats.
            internal V Low,High; // World bounds, m.
        }

        public readonly List<Piece> Pieces=new List<Piece>(); // Spatial mesh streams.
        public readonly List<(V At,V Out)> Lamps=new List<(V At,V Out)>(); // The quay's lanterns, where NeedleView puts real light. At: underside, world m. Out: unit direction away from the wall it hangs on, zero for one on a post.
        readonly Dictionary<(string,int,int),Piece> open=
            new Dictionary<(string,int,int),Piece>(); // Active material and cell buckets.
        readonly List<Front> fronts=new List<Front>(); // Shaft-bearing wall intervals.
        readonly List<Rubble> rubble=new List<Rubble>(); // Rooted rockfall candidates.
        readonly List<Vault> vaults=new List<Vault>(); // Excavated sea caves.
        readonly List<Bench> benches=new List<Bench>(); // Intertidal causeways.
        readonly List<RunSite> runs=new List<RunSite>(); // Candidate nesting faces.
        int triangles; // Completed triangle count.
        int birdCount; // Completed individual bird count.
        int nesting; // Current nesting province, zero outside eligible rock.

        // e,n are chart coordinates, m.
        static V P(float e,float n)=>ChartedWater.P(e,n);

        // x is a scalar. Result is a bounded fraction.
        static float Sat(float x)=>Max(0,Min(1,x));

        // a,b share units. t is an interpolation fraction.
        static float Mix(float a,float b,float t)=>a+(b-a)*t;

        // a,b,x share units. Result is a smooth fraction.
        static float Ease(float a,float b,float x)
        {
            float t=Sat((x-a)/(b-a)); // Interval fraction.
            return t*t*(3-2*t);
        }

        // x is a phase, cycles.
        static float Frac(float x)=>x-Floor(x);

        // a,b are integer sample indices.
        static float H(int a,int b)
        {
            unchecked
            {
                uint value=(uint)a*0x9e3779b1u+(uint)b*0x85ebca77u+
                           0x68bc21ebu; // Deterministic seed bits.
                value^=value>>16;
                value*=0x7feb352du;
                value^=value>>15;
                value*=0x846ca68bu;
                value^=value>>16;
                return (value&0xffffffu)/16777216f;
            }
        }

        // a,b are sample indices. Result is a signed fraction.
        static float R(int a,int b)=>2*H(a,b)-1;

        // a,b are integer counts or indices.
        static int MinI(int a,int b)=>a<b?a:b;
        static int MaxI(int a,int b)=>a>b?a:b;

        // x is a lattice coordinate. seed identifies a field.
        static float Field(float x,int seed)
        {
            int i=(int)Floor(x); // Lower sample index.
            float t=Frac(x); // Interval fraction.
            return Mix(R(i,seed),R(i+1,seed),t*t*(3-2*t));
        }

        // x,z are lattice coordinates. seed identifies a two-dimensional field.
        static float LandNoise(float x,float z,int seed)
        {
            int i=(int)Floor(x),j=(int)Floor(z); // Lower lattice indices.
            float a=Frac(x),b=Frac(z); // Local interpolation fractions.
            a=a*a*(3-2*a);
            b=b*b*(3-2*b);
            int k=seed+j*7919; // Lower row seed.
            return Mix(Mix(R(i,k),R(i+1,k),a),
                       Mix(R(i,k+7919),R(i+1,k+7919),a),b);
        }

        // p is a world point, m. width is a correlation distance, m.
        // seed selects an independent field.
        static float Region(V p,float width,int seed)=>
            LandNoise((p.X+.317f*p.Z)/width,(p.Z-.217f*p.X)/width,seed);

        // v is a direction. fallback is a unit direction for a zero input.
        static V Unit(V v,V fallback)
        {
            float q=v.LengthSquared(); // Squared input magnitude.
            return q>1e-14f?v/Sqrt(q):fallback;
        }

        // p is a world point, m. Result is its sea-level projection, m.
        static V Flat(V p)=>new V(p.X,0,p.Z);

        // angle is a compass bearing, radians.
        static V Rad(float angle)=>new V(Sin(angle),0,Cos(angle));

        // s is a material key. Result is the physical repeat width, m.
        static float Scale(string s)
        {
            switch(s)
            {
                case Rock:case Joint:case Birds:case CaveRock:return 7.6f;
                case Ash:case Breccia:return 9.3f;
                case Brown:case Rust:case Ochre:case Ravine:return 10.8f;
                case Moss:return 5.2f;
                case Tide:case Salt:return 5.8f;
                case Chalk:return 4.9f;
                case Grass:case Lip:return 9.6f;
                case Red:case Old:case Roof:case Green:case Tile:return 3.36f;
                case Wood:return 2.88f;
                case Pile:return 1.74f;
                case White:return 3.9f;
                case Rope:return .48f;
                case Rubber:return .92f;
                case Feather:case Wing:return .65f;
                default:return 1.8f;
            }
        }

        // p is a world position, m. n is a projection normal. s is a material.
        static UV Project(V p,V n,string s)
        {
            float x=Abs(n.X),y=Abs(n.Y),z=Abs(n.Z); // Projection weights.
            float k=Scale(s); // Repeat width, m.
            if(y>=Max(x,z))
                return new UV(p.X+.193f*p.Z,p.Z-.193f*p.X)/k;
            return new UV(x>z?p.Z:p.X,p.Y)/k;
        }

        // p is a world point, m. n is a projection normal. s is a mineral key.
        static UV StoneUV(V p,V n,string s)
        {
            float k=Scale(s); // Repeat width, m.
            if(Abs(n.Y)>.73f)return Project(p,Y,s);
            float u=Abs(n.X)>Abs(n.Z)?p.Z:p.X; // Horizontal coordinate, m.
            if(s==Brown || s==Rust || s==Ochre || s==Ravine)
                return new UV(u+.08f*Sin(p.Y*.36f),p.Y-.043f*u)/k;
            float v=p.Y+.13f*p.X-.076f*p.Z; // Inclined bedding coordinate, m.
            return new UV((u+.22f*Sin(v*.53f+u*.17f))/k,
                          (v+.17f*Sin(u*.74f+v*.13f))/k);
        }

        // s is a material key. a,b,c are triangle positions, m.
        Piece Bucket(string s,V a,V b,V c)
        {
            V mid=(a+b+c)/3; // Triangle centroid, m.
            var key=(s,(int)Floor(mid.X/Cell),(int)Floor(mid.Z/Cell)); // Bucket key.
            V lo=V.Min(a,V.Min(b,c)),hi=V.Max(a,V.Max(b,c)); // Triangle bounds, m.
            Piece piece; // Destination stream.
            if(open.TryGetValue(key,out piece))
            {
                V low=V.Min(lo,piece.Low),high=V.Max(hi,piece.High); // Merged bounds, m.
                if((high-low).LengthSquared()<=299f*299f)
                {
                    piece.Low=low;
                    piece.High=high;
                    return piece;
                }
            }
            piece=new Piece{Surface=s,Low=lo,High=hi};
            open[key]=piece;
            Pieces.Add(piece);
            return piece;
        }

        // stream is a mesh. p is a position, m. n is a unit normal.
        // uv is a texture coordinate, repeats.
        static void Vertex(Piece stream,V p,V n,UV uv)
        {
            stream.Points.Add(p);
            stream.Normals.Add(n);
            stream.Uv.Add(uv);
        }

        // n is a proposed shading normal. face is a geometric unit normal.
        static V Shading(V n,V face)
        {
            n=Unit(n,face);
            return V.Dot(n,face)>.36f?n:face;
        }

        // s is a material key. a,b,c are corners, m. f is the visible direction.
        // ua,ub,uc are texture repeats. na,nb,nc are optional shading normals.
        void T(string s,V a,V b,V c,V f,UV ua,UV ub,UV uc,
               V na=default,V nb=default,V nc=default)
        {
            V cross=V.Cross(b-a,c-a); // Double triangle area vector, square m.
            if(cross.LengthSquared()<1e-12f)return;
            if(V.Dot(cross,f)<0)
            {
                (b,c)=(c,b);
                (ub,uc)=(uc,ub);
                (nb,nc)=(nc,nb);
                cross=-cross;
            }
            V face=V.Normalize(cross); // Unit geometric normal.
            Piece stream=Bucket(s,a,b,c); // Destination mesh.
            Vertex(stream,a,Shading(na,face),ua);
            Vertex(stream,b,Shading(nb,face),ub);
            Vertex(stream,c,Shading(nc,face),uc);
            triangles++;
        }

        // s is a material key. a,b,c are corners, m. f faces out.
        void Tri(string s,V a,V b,V c,V f)
        {
            V n=Unit(V.Cross(b-a,c-a),Y); // Projection normal.
            T(s,a,b,c,f,Project(a,n,s),Project(b,n,s),Project(c,n,s));
        }

        // s is a material key. a,b,c,d are perimeter corners, m. f faces out.
        void Q(string s,V a,V b,V c,V d,V f)
        {
            V n=Unit(V.Cross(b-a,d-a),Y); // Common projection normal.
            UV u=Project(a,n,s),v=Project(b,n,s); // First edge, repeats.
            UV w=Project(c,n,s),z=Project(d,n,s); // Opposite edge, repeats.
            T(s,a,b,c,f,u,v,w);
            T(s,a,c,d,f,u,w,z);
        }

        // s is a material key. a,b,c,d are corners, m. f faces out.
        // u0,u1,v0,v1 are texture bounds, repeats. l,r are shading directions.
        void Sheet(string s,V a,V b,V c,V d,V f,float u0,float u1,
                   float v0,float v1,V l=default,V r=default)
        {
            UV u=new UV(u0,v0),v=new UV(u1,v0); // Lower edge, repeats.
            UV w=new UV(u1,v1),z=new UV(u0,v1); // Upper edge, repeats.
            T(s,a,b,c,f,u,v,w,l,r,r);
            T(s,a,c,d,f,u,w,z,l,r,l);
        }

        // s is a material key. o is a centre, m. a,b are half-axes, m.
        // f is the visible direction.
        void Panel(string s,V o,V a,V b,V f)
        {
            float k=Scale(s); // Repeat width, m.
            float u=Frac(o.X*.173f+o.Z*.091f); // Horizontal phase, repeats.
            float v=Frac(o.Y*.277f+o.Z*.063f); // Vertical phase, repeats.
            Sheet(s,o-a-b,o+a-b,o+a+b,o-a+b,f,
                  u,u+2*a.Length()/k,v,v+2*b.Length()/k);
        }

        // s is a material key. o is a centre, m. a,b,c are half-axes, m.
        void Solid(string s,V o,V a,V b,V c)
        {
            Panel(s,o+a,c,b,a);
            Panel(s,o-a,c,b,-a);
            Panel(s,o+c,a,b,c);
            Panel(s,o-c,a,b,-c);
            Panel(s,o+b,a,c,b);
            Panel(s,o-b,a,c,-b);
        }

        // s is a material key. o is a centre, m. w,h,d are full dimensions, m.
        void Box(string s,V o,float w,float h,float d)=>
            Solid(s,o,X*(w*.5f),Y*(h*.5f),Z*(d*.5f));

        // s is a material key. a,b are end centres, m. w,d are dimensions, m.
        void Beam(string s,V a,V b,float w,float d)
        {
            V t=Unit(b-a,Y); // Longitudinal unit direction.
            V u=Unit(V.Cross(t,Abs(t.Y)>.94f?Z:Y),X); // Section unit axis.
            V v=V.Cross(t,u); // Second section unit axis.
            Solid(s,(a+b)*.5f,u*(w*.5f),(b-a)*.5f,v*(d*.5f));
        }

        // s is a material key. p is a base centre, m. r,t are radii, m.
        // h is height, m. count is the side count. smooth enables curved shading.
        void Drum(string s,V p,float r,float t,float h,int count,bool smooth=true)
        {
            float k=Scale(s); // Repeat width, m.
            float width=Turn*(r+t)*.5f/k; // Circumference, repeats.
            float slope=(r-t)/h; // Radial gradient, m/m.
            for(int i=0;i<count;i++) // i is a circumferential segment.
            {
                int next=(i+1)%count; // Wrapped endpoint index.
                V a=Rad(Turn*i/count),b=Rad(Turn*next/count); // Radial units.
                V q=p+a*r,w=p+b*r; // Lower edge, m.
                V e=p+b*t+Y*h,f=p+a*t+Y*h; // Upper edge, m.
                V na=smooth?Unit(a+Y*slope,a):V.Zero; // First shading normal.
                V nb=smooth?Unit(b+Y*slope,b):V.Zero; // Second shading normal.
                Sheet(s,q,w,e,f,a+b,width*i/count,width*(i+1)/count,
                      p.Y/k,(p.Y+h)/k,na,nb);
                Tri(s,p+Y*h,f,e,Y);
                Tri(s,p,w,q,-Y);
            }
        }

        // s is a material key. p is a centre, m. a,b are unit plane axes.
        // radius,tube are radii, m. n,m are ring and section segment counts.
        void Ring(string s,V p,V a,V b,float radius,float tube,int n,int m)
        {
            V axis=Unit(V.Cross(a,b),Y); // Ring axis.
            float k=Scale(s); // Repeat width, m.
            for(int i=0;i<n;i++) // i is a ring segment.
            {
                float u=Turn*i/n,v=Turn*((i+1)%n)/n; // Ring angles, radians.
                V left=a*Cos(u)+b*Sin(u),right=a*Cos(v)+b*Sin(v); // Unit radii.
                for(int j=0;j<m;j++) // j is a section segment.
                {
                    float g=Turn*j/m,h=Turn*((j+1)%m)/m; // Section angles, radians.
                    V n0=left*Cos(g)+axis*Sin(g),n1=right*Cos(g)+axis*Sin(g); // Normals.
                    V n2=right*Cos(h)+axis*Sin(h),n3=left*Cos(h)+axis*Sin(h); // Normals.
                    V q=p+left*radius+n0*tube,w=p+right*radius+n1*tube; // Edge, m.
                    V e=p+right*radius+n2*tube,f=p+left*radius+n3*tube; // Edge, m.
                    float u0=Turn*i*radius/(n*k),u1=Turn*(i+1)*radius/(n*k); // Repeats.
                    float v0=Turn*j*tube/(m*k),v1=Turn*(j+1)*tube/(m*k); // Repeats.
                    V outward=n0+n1+n2+n3; // Mean outward direction.
                    T(s,q,w,e,outward,new UV(u0,v0),new UV(u1,v0),
                      new UV(u1,v1),n0,n1,n2);
                    T(s,q,e,f,outward,new UV(u0,v0),new UV(u1,v1),
                      new UV(u0,v1),n0,n2,n3);
                }
            }
        }

        sealed class Station
        {
            internal V Edge,Near,Far; // Chart shore and inland guide points, m.
            internal V In; // Inland displacement per profile metre.
            internal V Foot,Head,Top; // Wall foot, contact and crest, m.
            internal V Wet,Toe,Apron; // Waterline and shelf vertices, m.
            internal V[] Cap; // Shared cap vertices, m.
            internal Sample[] Beds; // Shared bed vertices and contour values.
            internal float Along,D,Width; // Coastal and segment chainage and length, m.
            internal float Cold,Bay,Wall; // Geological and harbour influence fractions.
            internal float Crown,Join,Set; // Crest, contact and backing setback, m.
            internal float Cut,Scar,Cause,Back; // Incision, rockfall, bench and burial fractions.
            internal float Opening; // Signed opening-width fraction.
            internal float Corner; // Re-entrant cleft weight.
            internal float Fringe; // Turf slope rise, m.
            internal float Loop; // Closed shore perimeter, m.
            internal float Gully,Chute; // Persistent and upper incision, m.
            internal float Fan; // Scree apron rise, m.
            internal float Rear; // Return skyline closure fraction.
            internal int Segment,Seed,Cave; // Segment, variation and excavation identifiers.
            internal bool Island,Return,Basalt,Low; // Profile type flags.
            internal V Tangent; // Warm shore unit tangent.
            internal float Slide; // Permitted lateral movement, m.
            internal float Arch; // Local undercut strength, fraction.
            internal float Fall; // Local rockfall coverage, fraction.
            internal int RimRow; // Last deferred upright wall sample index.
            internal int Slab; // Persistent fracture block identifier.
            internal int Hollow; // Slab index of a fallen flake's hollow.
            internal int JointId; // Shared fracture identifier.
            internal float JointQ; // Undeformed fracture chainage, m.
            internal float Relief; // Broad buttress setback, m.
            internal float Step; // Persistent slab setback, m.
            internal float Recess; // Sheltered bay coverage, fraction.
            internal float RimDepth; // Upper rock setback, m.
            internal float BackDepth; // Grass crest setback, m.
            internal float FanWidth; // Local scree fan run, m.
            internal float FanWeight; // Rounded fan coverage, fraction.
            internal V GuideRate; // Change in inward guide per alongshore metre.
            internal bool[] Keep; // Retained upright wall rows.
            internal int Neighbours; // Number of incident warm intervals.
            internal V[] OldLeft,OldRight; // Original adjacent inland profiles, m.
            internal float Inset; // Common physical mainland bay setback, m.
            internal float Gorge=1000; // Signed distance from the nearest major cleft, m.
            internal float GorgeWidth; // Major cleft foot half-width, m.
            internal float GorgeDepth; // Maximum additional cleft penetration, m.
            internal float GorgeDrop; // Maximum crest incision, m.
            internal float Contact=1000; // Distance from the nearest basalt contact, m.
            internal V[] Beach; // Shared cross-shore beach vertices, m.
            internal Station Mate; // Opposite bank of a fracture.
            internal bool SplitFoot; // Extra lower-wall station on the following interval.
            internal bool OriginalEdge; // Unmodified warm transition boundary flag.
            internal int Blocks; // Number of independent upright blocks.
            internal int Pocket=-1; // Hollow-bearing block index, or minus one.
            internal int[] Rank; // Retention tier for each upright vertex.
            internal float SlabHeight; // Reference exposed height for the slab, m.
            internal float Nose; // Headland crown displacement, m.
            internal float Tributary; // Secondary ravine incision, m.
            internal float GuideMove; // Additional inland guide reach, m.
            internal bool Flank; // Steep bay side flag.

            // d is the inland profile coordinate, m.
            internal V At(float d)
            {
                if(d<=Shoulder)return Edge+In*d;
                return V.Lerp(Near,Far,Sat((d-Shoulder)/(Reach-Shoulder)));
            }

            // d is physical distance along the horizontal profile, m.
            internal V RockPoint(float d)=>Edge+Unit(In,-Z)*d;
        }

        struct Sample
        {
            internal V Point; // World position, m.
            internal V Normal; // Shared shading normal.
            internal float Sod; // Signed vegetation coverage.
            internal float Wet; // Moisture fraction.
            internal float Dye; // Signed mineral field.
            internal float Fresh; // Signed fresh exposure field.
            internal float LipWeight; // Sharp geological edge fraction.
            internal float U,Vv; // Continuous warm surface coordinates, m.
            internal bool Warm; // Warm surface mapping flag.
        }

        struct RunSite
        {
            internal Sample A,B,C; // Ordered face corners, m.
            internal string Mat; // Underlying material key.
            internal int Province,Seed; // Region and variation indices.
            internal float Score; // Deterministic selection rank.
        }

        struct Front
        {
            internal V A,B,C,D; // Left and right foot and contact positions, m.
            internal V T,F; // Along-wall and seaward unit axes.
            internal V L,R; // Safe shoreline anchors, m.
            internal float W,Gate; // Wall length, m, and harbour fraction.
            internal float Corner; // Cleft fraction.
            internal int Run,Seed; // Mesh and variation identifiers.
            internal bool Interior,Jamb,Dark; // Cave lining and lighting flags.
        }

        struct Rubble
        {
            internal V P,T,F; // Root position, m, and horizontal unit axes.
            internal float Size; // Nominal block radius, m.
            internal int Seed; // Variation index.
            internal string Mat; // Mineral key.
        }

        sealed class Vault
        {
            internal readonly List<Station> Line=new List<Station>(); // Ordered mouth profiles.
            internal int Id; // Excavation identifier.
        }

        struct Bench
        {
            internal V A,B,C,D; // Water and wall corners, m.
            internal int Id; // Causeway variation index.
        }

        struct Shaft
        {
            internal V A,B,T,F,Edge; // Endpoints, m, horizontal axes and shore anchor, m.
            internal float Width,Height,Gate; // Spacing, m, survival and harbour fractions.
            internal int Id,Bundle,Index,Joints; // Variation indices and fracture count.
            internal bool Inside,Jamb,Dark; // Cave and jamb flags.
            internal string Tone; // Principal basalt material.
        }

        // The mainland polygons meet at the western headland.
        static V[] CoastPath()
        {
            V[] west=NeedleSound.Map.Land[0],north=NeedleSound.Map.Land[1]; // Polygons, m.
            var result=new List<V>(); // Ordered exposed shore, m.
            for(int i=3;i<north.Length-1;i++)result.Add(north[i]); // Northern vertex.
            for(int i=4;i<west.Length-1;i++)result.Add(west[i]); // Southern vertex.
            return result.ToArray();
        }

        // path is the ordered shoreline, m. i is a vertex index.
        static V Miter(V[] path,int i)
        {
            V before=Unit(path[i]-path[MaxI(0,i-1)],V.Zero); // Incoming tangent.
            V after=Unit(path[MinI(path.Length-1,i+1)]-path[i],V.Zero); // Outgoing tangent.
            if(i==0)before=after;
            if(i==path.Length-1)after=before;
            V a=V.Cross(Y,before),b=V.Cross(Y,after); // Inward normals.
            return (a+b)/Max(.82f,1+V.Dot(a,b));
        }

        // p is a shoreline vertex, world m.
        static V InlandDirection(V p)
        {
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            if(en.Z>821)return Z;
            if(Abs(en.Z-820)<.1f)return new V(-.88f,0,.64f);
            if(en.Z>253 && en.X<400)return -X;
            if(Abs(en.Z-252)<.1f)return new V(-.89f,0,-.65f);
            return -Z;
        }

        // en is a chart point, m. Result is the columnar geology fraction.
        static float Geology(V en)
        {
            float west=1-Ease(475,560,en.X); // Western headland weight.
            float reach=1-Ease(505,600,en.Z); // Western flow termination.
            float south=Ease(730,805,en.X)*(1-Ease(1220,1310,en.X)); // Southern flow.
            float north=Ease(1020,1100,en.X)*(1-Ease(1540,1630,en.X)); // Northern flow.
            return en.Z>850?north:Max(west*reach,south);
        }

        // p is a horizontal world point, m. Result is ground elevation, m.
        static float HarbourGrade(V p)
        {
            V c=ChartedWater.EN(p); // Chart coordinates, m.
            float x=(c.X-LightE)/27,z=(c.Z-LightN)/19; // Knoll coordinates, fractions.
            float r=Sqrt(x*x+z*z); // Elliptical radius, fraction.
            float shoulder=1-Ease(.21f,1.16f,r); // Knoll weight.
            float rough=.55f*Sin(c.X*.38f+c.Z*.31f)+.33f*Sin(c.Z*.66f-c.X*.21f)
                       +.19f*Sin(c.X*1.27f); // Surface relief, m.
            float ground=1.32f+3.1f*Ease(130,62,c.X)
                        +.24f*Sin(c.X*.12f)*Cos(c.Z*.17f); // Low ground elevation, m.
            float h=Mix(ground,10.86f+.12f*rough,shoulder)
                   +rough*Ease(.16f,.43f,r)*(1-Ease(.74f,1.25f,r)); // Knoll elevation, m.
            float pier=Ease(122,130,c.X)*(1-Ease(17,22,Abs(c.Z-300))); // Pier overlap.
            return Mix(h,.27f,pier);
        }

        // Each pair is chainage and backing setback, m.
        static readonly float[][] Plans={
            new float[]{0,5,23,5,29,15.6f,57,15.6f,63,5,
                        101,5,107,16.5f,135,16.5f},
            new float[]{0,16.5f,18,16.5f,24,5.1f,46,5.1f,
                        53,16.9f,73,16.9f},
            new float[]{0,16.9f,15,16.9f,24,12,88,12,98,15.8f,112,15.8f},
            new float[]{0,15.8f,10,15.8f,16,5,22,5,28,15.1f,
                        58,15.1f,64,4.9f,96,4.9f,102,16.7f,129,16.7f,
                        135,5.2f,157,5.2f,163,15.1f,188,15.1f},
            new float[]{0,15.1f,23,15.1f,29,5.1f,62,5.1f,
                        68,15.3f,99,15.3f,105,5.2f,137,5.2f,
                        143,16.8f,165,16.8f,172,5,194,5}
        }; // Harbour plan controls, m.

        // a is the chart segment's first point, world m.
        static int PlanIndex(V a)
        {
            V p=ChartedWater.EN(a); // Chart coordinates, m.
            if(Abs(p.X-100)<.1f && Abs(p.Z-560)<.1f)return 0;
            if(Abs(p.X-130)<.1f && Abs(p.Z-430)<.1f)return 1;
            if(Abs(p.X-150)<.1f && Abs(p.Z-362)<.1f)return 2;
            if(Abs(p.X-138)<.1f && Abs(p.Z-252)<.1f)return 3;
            if(Abs(p.X-310)<.1f && Abs(p.Z-180)<.1f)return 4;
            return -1;
        }

        // plan contains chainage and setback pairs, m. d is chainage, m.
        static float PlanDepth(float[] plan,float d)
        {
            for(int i=2;i<plan.Length;i+=2) // i is a control coordinate.
                if(d<=plan[i])
                    return Mix(plan[i-1],plan[i+1],
                               Sat((d-plan[i-2])/(plan[i]-plan[i-2])));
            return plan[plan.Length-1];
        }

        // plan is a harbour segment index. Result is opening centre, m.
        static float CaveCentre(int plan)=>plan==0?82:plan==3?80:plan==4?45:-100;

        // plan is a harbour segment index. Result is opening half-width, m.
        static float CaveHalf(int plan)=>plan==0?7.45f:plan==3?7.2f:7.05f;

        // p is a world point, m. Result is fresh rockfall coverage.
        static float Scars(V p)
        {
            float a=V.Distance(p,P(1850,1112))/20; // North coast scar radius fraction.
            float b=V.Distance(p,P(625,68))/17; // South coast scar radius fraction.
            float c=V.Distance(p,P(1036,452))/16; // Island south scar radius fraction.
            float d=V.Distance(p,P(1258,521))/21; // Island east scar radius fraction.
            float e=V.Distance(p,P(1110,683))/15; // Island north scar radius fraction.
            return 1-Ease(.18f,1,Min(Min(a,b),Min(c,Min(d,e))));
        }

        // s is a station. u is height above the foot as a fraction.
        // This field retains the original outer basalt crest erosion.
        static float Drain(Station s,float u)
        {
            float q=s.Along; // Coastal chainage, m.
            int seed=s.Island?1441:1481; // Drainage province index.
            int cell=(int)Floor(q/83); // Broad drainage cell.
            float result=0; // Maximum local incision weight.
            for(int i=cell-1;i<=cell+1;i++) // i is a neighbouring watershed.
            {
                float centre=(i+.5f)*83+24*R(i,seed); // Main channel coordinate, m.
                float bend=(2.2f+4.7f*H(i,seed+1))*Sin(u*4.4f+4*H(i,seed+2)); // Bend, m.
                float width=5.4f+8.4f*H(i,seed+3); // Gully half-width, m.
                float strength=.36f+.64f*H(i,seed+4); // Drainage strength.
                float reach=H(i,seed+5)>.55f?1:Ease(.16f,.72f,u); // Channel persistence.
                float dist=Abs(q-centre-bend)/width; // Normalised channel distance.
                float cut=(1-Ease(.04f,1.17f,dist))*strength*reach; // Main incision.
                result=Max(result,cut);
                float tributary=centre+19+21*H(i,seed+6); // Secondary axis, m.
                float gap=Abs(q-tributary+3.3f*u)/(3.5f+4*H(i,seed+7)); // Chute distance.
                float chute=(1-Ease(.07f,1,gap))*Ease(.26f,.74f,u); // Short chute weight.
                result=Max(result,chute*(.31f+.48f*H(i,seed+8)));
            }
            float a=V.Distance(s.Edge,P(1060,440))/36; // Island bowl radius fraction.
            float b=V.Distance(s.Edge,P(1756,1090))/47; // Mainland bowl radius fraction.
            float c=V.Distance(s.Edge,P(1470,187))/43; // Southern bowl radius fraction.
            float bowl=1-Ease(.12f,1,Min(a,Min(b,c))); // Broad hollow weight.
            return Sat(Max(result,bowl*(.72f+.28f*u)));
        }

        // s is a profile. width is correlation length, m. seed selects a field.
        // Periodic blending keeps the island's closing profile continuous.
        static float CoastField(Station s,float width,int seed)
        {
            float q=s.Along; // Coastal chainage, m.
            float a=Field(q/width,seed); // Unwrapped field.
            if(s.Loop<=0)return a;
            float b=Field((q-s.Loop)/width,seed); // Wrapped continuation.
            return Mix(a,b,Ease(s.Loop-96,s.Loop-12,q));
        }

        // s is a brown cliff station. u is relative height.
        // minor selects tributary chutes. Result is incision, m.
        static float Channel(Station s,float u,bool minor)
        {
            int seed=s.Island?1451:1491; // Drainage province index.
            int count=s.Loop>0?MaxI(1,(int)Round(s.Loop/68)):0; // Closed watershed count.
            float span=count>0?s.Loop/count:72; // Watershed spacing, m.
            float q=s.Along; // Shore chainage, m.
            int cell=(int)Floor(q/span); // Local watershed index.
            float result=0; // Deepest local incision, m.
            for(int i=cell-1;i<=cell+1;i++) // i is a neighbouring watershed.
            {
                int k=count>0?(i+count)%count:i; // Wrapped watershed identifier.
                float centre=(i+.5f+.21f*R(k,seed))*span; // Channel centre, m.
                float width=9.4f+24.6f*H(k,seed+1); // Outer drainage half-width, m.
                float depth=6.8f+9.2f*H(k,seed+2); // Maximum incision, m.
                float bend=(1.1f+2.7f*H(k,seed+3))*
                           Sin(3.4f*u+Turn*H(k,seed+4)); // Channel meander, m.
                float floor=.075f+.115f*H(k,seed+9); // Flat floor half-width fraction.
                float flank=.31f+.24f*H(k,seed+10); // Outer cleft half-width fraction.
                if(minor)
                {
                    centre+=19+18*H(k,seed+5);
                    width=5.3f+6.5f*H(k,seed+6);
                    depth=2+3*H(k,seed+7);
                    bend=2.6f*(u-.6f)*R(k,seed+8);
                    floor=.045f;
                    flank=.73f;
                }
                float x=Abs(q-centre-bend)/width; // Normalised channel distance.
                float inner=1-Ease(floor,flank,x); // Steep cleft coverage.
                float outer=1-Ease(.12f,1,x); // Broad catchment coverage.
                float weight=.87f*inner+.13f*outer; // Combined incision fraction.
                result=Max(result,weight*depth);
            }
            if(!minor)
            {
                float a=V.Distance(s.Edge,P(1060,440))/34; // Island hollow radius fraction.
                float b=V.Distance(s.Edge,P(1756,1090))/35; // North hollow radius fraction.
                float c=V.Distance(s.Edge,P(1470,187))/33; // South hollow radius fraction.
                float radius=Min(a,Min(b,c)); // Nearest hollow radius fraction.
                float bowl=14.6f*(1-Ease(.09f,1,radius)); // Bowl incision, m.
                result=Max(result,bowl);
            }
            return result;
        }

        // p is an island sample position, m. Result is drainage incision, m.
        static float Drainage(V p)
        {
            float x=p.X-Summit.X,z=p.Z-Summit.Z; // Island offsets, m.
            float a=x+.32f*z-12+7*Sin(z*.052f)+3*Region(p,19,520); // West channel, m.
            float b=x-.54f*z-59+9*Sin(z*.037f+.4f); // East channel, m.
            float c=z+.24f*x-32+8*Sin(x*.042f); // Northern hollow, m.
            return 10.5f*Exp(-a*a/119)*Ease(5,84,-z)
                  +7.7f*Exp(-b*b/91)*Ease(4,87,-z)
                  +5.4f*Exp(-c*c/156)*Ease(15,94,-x);
        }

        // p is an island sample position, m. Result is dome elevation, m.
        static float IslandHigh(V p)
        {
            float x=p.X-Summit.X,z=p.Z-Summit.Z; // Summit offsets, m.
            float a=(x+20)/104,b=(z-7)/83; // Main dome coordinates, fractions.
            float c=(x-51)/72,d=(z+14)/67; // Eastern shoulder coordinates, fractions.
            float ridge=58*Exp(-1.17f*(a*a+b*b))+
                        21*Exp(-1.31f*(c*c+d*d)); // Summit relief, m.
            float fold=4.3f*Region(p,51,521)+2.15f*Region(p,23,522)
                      +.93f*Region(p,11,523); // Surface undulation, m.
            return 50+ridge+fold-.82f*Drainage(p);
        }

        // p is a mainland sample position, m. Result is upland elevation, m.
        static float MainlandHigh(V p)
        {
            float broad=Region(p,172,530); // Mountain field.
            float hills=Region(p,78,531); // Hill field.
            float folds=Region(p,33,532); // Fold field.
            float run=Region(p,46,533)+.23f*Region(p,19,534); // Drainage field.
            float erosion=11*(1-Ease(.015f,.26f,Abs(run))); // Gully depth, m.
            return 101+34*broad+19*hills+7.5f*folds+
                   2.7f*Region(p,15,535)-erosion;
        }

        // s is a brown coast station.
        static void DescribeWarm(Station s)
        {
            float broad=Region(s.Edge,102,410); // Regional relief field.
            float rib=Region(s.Edge,43,411); // Buttress field.
            float high=s.Island?IslandHigh(s.Near):MainlandHigh(s.Near); // Upland height, m.
            float cap=s.Island?49+6.3f*broad+4.6f*rib:
                                63+14.3f*broad+8.7f*rib; // Uncut crown, m.
            float lower=Channel(s,0,false); // Incision at the root, m.
            float upper=Channel(s,1,false); // Incision at the rim, m.
            float chute=Channel(s,1,true); // Upper tributary incision, m.
            float cut=Sat((lower*.57f+upper*.43f)/13.8f); // Persistent drainage fraction.
            float basin=Ease(3.5f,11.2f,lower); // Scree floor fraction.
            float billow=2.1f*CoastField(s,24,454)+
                         .86f*CoastField(s,9.3f,455); // Crown undulation, m.
            float dip=6.9f*Ease(1,15,upper)+.74f*chute; // Crest incision, m.
            s.Crown=Max(s.Island?32:34,Min(high-1.6f,cap+billow-dip));
            s.Cut=cut;
            s.Gully=lower;
            s.Chute=chute;
            s.Scar=Scars(s.Edge);
            s.Arch=WarmArch(s);
            float tongue=Ease(-.57f,.62f,CoastField(s,10.7f,450)+
                         .38f*CoastField(s,4.7f,451)); // Hanging turf fraction.
            float fringe=3.25f+8.65f*tongue+1.85f*cut+
                         .52f*R(s.Seed,452); // Turf slope rise, m.
            s.Fringe=Min(.285f*s.Crown,Max(3.1f,Min(14,fringe)));
            float falls=CoastField(s,17.8f,456)+
                        .32f*CoastField(s,6.1f,457); // Rockfall supply field.
            s.Fall=Max(Ease(.08f,.68f,falls),Max(s.Scar,basin));
            float root=.46f+.61f*(1+CoastField(s,11,458))+
                       .21f*R(s.Seed,459); // Sound rock setback, m.
            root=Max(.19f,root);
            float debris=s.Fall*(.45f+1.16f*H(s.Seed,460)); // Broken ledge run, m.
            float depth=root+debris+lower; // Physical root setback, m.
            float room=Flat(s.Near-s.Edge).Length(); // Available guide length, m.
            depth=Min(depth,room*.48f);
            s.Fan=Min(.21f*s.Crown,basin*(.36f+.52f*lower));
            s.Set=depth/Max(.01f,s.In.Length());
        }

        // s is a coast station. plan selects the harbour plan or minus one.
        static void Describe(Station s,int plan)
        {
            V en=ChartedWater.EN(s.Edge); // Chart position, m.
            float q=s.Along,d=s.D; // Coastal and segment chainage, m.
            float range=V.Distance(s.Edge,P(170,330)); // Harbour distance, m.
            float broad=Region(s.Edge,102,410); // Broad relief field.
            float rib=Region(s.Edge,43,411); // Regional buttress field.
            float chip=.31f*Field(q/7,412)+.16f*R(s.Seed,413); // Crest chips, m.
            float wear=Field(q/17,414); // Near-water erosion field.
            s.Cold=s.Island?0:Geology(en);
            s.Bay=s.Island?0:1-Ease(285,470,range);
            s.Wall=1;
            s.Basalt=!s.Island && s.Cold>.38f;
            s.Cut=Drain(s,.19f);
            s.Scar=Scars(s.Edge);
            s.Fringe=1.15f+3.44f*Ease(-.6f,.71f,Field(q/9,450))
                    +.64f*H(s.Seed,451);

            float upperCut=Drain(s,1); // Crest drainage influence.
            if(!s.Basalt)
            {
                DescribeWarm(s);
                return;
            }

            float outer=Max(27,63+21*broad+12*rib-9*upperCut+chip); // Outer crest, m.
            float plateau=79-9*Ease(395,405,en.Z)-11*Ease(501,512,en.Z)
                          -8*Ease(218,230,en.X)-12*Ease(362,377,en.X); // Harbour terraces, m.
            float harbour=plateau+1.86f*Field(q/79,415)+chip; // Harbour crown, m.
            s.Crown=Mix(outer,harbour,s.Bay);
            s.Set=Max(3.85f,5.8f+1.86f*wear+3.4f*Ease(.1f,.8f,rib));
            float contactShift=0; // Local contact adjustment, m.

            if(plan>=0)
            {
                float[] controls=Plans[plan]; // Plan control pairs, m.
                s.Set=PlanDepth(controls,d)+.12f*Field(q/5.4f,416);
                float bay=Ease(5.2f,15.2f,s.Set); // Recess fraction.
                float shoulder=1-bay; // Projecting buttress fraction.
                float block=Field(q/31,417); // Local headland variation.
                s.Crown+=shoulder*(4.6f+1.9f*block)-bay*(1.2f+.8f*block);
                contactShift=shoulder*(2.55f+.61f*block)-.58f*bay;
                for(int k=2;k+2<controls.Length;k+=2) // k is a plan corner.
                {
                    float delta=controls[k+1]-Min(controls[k-1],controls[k+3]); // Relief, m.
                    if(delta>4)
                        s.Corner=Max(s.Corner,1-Ease(.1f,2.85f,Abs(d-controls[k])));
                }
                float first=plan==0?30:plan==3?29:plan==4?69:-100; // Bench start, m.
                float last=plan==0?56:plan==3?57:plan==4?98:-100; // Bench end, m.
                if(first>0)s.Cause=Ease(first-3,first,d)*(1-Ease(last,last+3,d));
                float centre=CaveCentre(plan),half=CaveHalf(plan); // Mouth centre and half-width, m.
                if(centre>0 && Abs(d-centre)<=half+.003f)
                {
                    s.Cave=plan==0?1:plan==3?2:3;
                    s.Opening=Max(-1,Min(1,(d-centre)/half));
                    s.Set=plan==0?5:plan==3?4.9f:5.1f;
                }
                if(plan==2 && d>10.2f && d<100.1f)
                {
                    s.Low=true;
                    s.Wall=0;
                    s.Set=Max(12,s.Set);
                    s.Crown=HarbourGrade(s.At(24));
                    s.Join=s.Crown;
                    return;
                }
                if(plan==2)
                {
                    s.Set=16.7f;
                    s.Crown=Min(s.Crown,55.5f);
                }
            }
            float fraction=.493f+.043f*Field(q/76,418)+
                           .031f*Field(q/113,419); // Contact fraction.
            s.Join=Max(.4f*s.Crown,Min(.64f*s.Crown,
                   s.Crown*fraction+contactShift+.21f*R(s.Seed,420)));
            if(s.Cave!=0)
            {
                float u=Abs(s.Opening); // Normalised distance from arch axis.
                float spring=Max(18.4f,s.Join-7.4f); // Roof spring elevation, m.
                float pointed=Pow(Max(0,1-u),.59f); // Pointed arch shape.
                s.Join=Mix(spring,s.Join+3.1f,pointed)+
                       .38f*Sin(PI*u)*R(s.Seed,421);
            }
        }

        // list receives distances, m. a,b are endpoints, m. step is spacing, m.
        static void Divide(List<float> list,float a,float b,float step)
        {
            int n=MaxI(1,(int)Ceiling((b-a)/step)); // Interval count.
            for(int i=0;i<n;i++)list.Add(Mix(a,b,(float)i/n)); // i is an interval start.
        }

        // path is an ordered shore, m. ring selects the island.
        // start is the first station variation index.
        static List<Station> Stations(V[] path,bool ring,int start)
        {
            var result=new List<Station>(); // Shared coast stations.
            int last=path.Length-1,seed=start; // Last vertex and next seed.
            float along=0,perimeter=0; // Accumulated and closed chainage, m.
            V[] near=new V[path.Length],far=new V[path.Length]; // Profile guides, m.
            for(int i=0;i<=last;i++) // i is a chart vertex.
            {
                if(ring)
                {
                    near[i]=V.Lerp(path[i],Summit,.405f);
                    far[i]=Summit;
                    if(i>0)perimeter+=V.Distance(path[i-1],path[i]);
                }
                else
                {
                    near[i]=path[i]+Miter(path,i)*Shoulder;
                    far[i]=near[i]+InlandDirection(path[i])*(Reach-Shoulder);
                }
            }

            for(int i=0;i<last;i++) // i is a chart segment.
            {
                V a=path[i],b=path[i+1]; // Segment endpoints, m.
                float length=V.Distance(a,b); // Segment length, m.
                int plan=ring?-1:PlanIndex(a); // Local plan identifier.
                var cuts=new List<float>{0,length}; // Required feature coordinates, m.
                if(plan>=0)
                {
                    float[] controls=Plans[plan]; // Plan control coordinates, m.
                    for(int k=2;k<controls.Length;k+=2) // k is a control coordinate.
                        if(controls[k]<length-.01f)cuts.Add(controls[k]);
                    if(plan==0){cuts.Add(30);cuts.Add(56);}
                    if(plan==3){cuts.Add(29);cuts.Add(57);}
                    if(plan==4){cuts.Add(69);cuts.Add(98);}
                    if(plan==2)
                    {
                        cuts.Add(10);cuts.Add(11);
                        cuts.Add(99);cuts.Add(100.3f);
                    }
                    float centre=CaveCentre(plan),half=CaveHalf(plan); // Opening dimensions, m.
                    if(centre>0)
                    {
                        cuts.Add(centre-half);
                        cuts.Add(centre);
                        cuts.Add(centre+half);
                    }
                }
                cuts.Sort();
                var distances=new List<float>(); // Original station distances, m.
                for(int k=0;k<cuts.Count-1;k++) // k is a feature interval.
                {
                    float l=cuts[k],r=cuts[k+1]; // Interval coordinates, m.
                    if(r-l<.001f)continue;
                    V mid=V.Lerp(a,b,(l+r)*.5f/length); // Midpoint, m.
                    float cold=Geology(ChartedWater.EN(mid)); // Columnar weight.
                    float spacing=ring?3.29f:cold>.32f?3.82f:4.86f; // Sampling distance, m.
                    if(plan>=0)
                    {
                        float delta=PlanDepth(Plans[plan],r)-PlanDepth(Plans[plan],l); // Step, m.
                        float ratio=Sqrt(1+delta*delta/((r-l)*(r-l))); // Plan length ratio.
                        spacing=2.18f/ratio;
                        if(Abs((l+r)*.5f-CaveCentre(plan))<CaveHalf(plan))
                            spacing=.98f;
                        if(plan==2 && l>=11 && r<=99)spacing=3.1f;
                    }
                    Divide(distances,l,r,spacing);
                }
                for(int k=0;k<distances.Count;k++) // k is a coast station.
                {
                    float d=distances[k],t=d/length; // Chainage, m, and segment fraction.
                    V edge=V.Lerp(a,b,t),guide=V.Lerp(near[i],near[i+1],t); // Guides, m.
                    var s=new Station{
                        Edge=edge,Near=guide,Far=V.Lerp(far[i],far[i+1],t),
                        In=(guide-edge)/Shoulder,Along=along+d,D=d,Width=length,
                        Segment=i,Seed=seed++,Island=ring,Loop=perimeter
                    }; // Shared station.
                    Describe(s,plan);
                    result.Add(s);
                }
                along+=length;
            }
            if(ring)result.Add(result[0]);
            else
            {
                var end=new Station{
                    Edge=path[last],Near=near[last],Far=far[last],
                    In=(near[last]-path[last])/Shoulder,Along=along,
                    D=V.Distance(path[last-1],path[last]),Seed=seed,Segment=last-1
                }; // Terminal profile.
                Describe(end,-1);
                result.Add(end);
            }
            return RefineWarm(result,ring);
        }

        // source contains original station seeds. ring selects the closed island.
        static List<Station> RefineWarm(List<Station> source,bool ring)
        {
            if(!ring)ColdNeighbours(source);
            var line=new List<Station>(); // Refined coastal stations.
            int last=source.Count-1; // Terminal source index.
            int extra=ring?68000:40000; // Independent warm seed range.
            int serial=ring?24000:1000; // Independent geological block index.

            for(int i=0;i<last;) // i is a retained run boundary.
            {
                Station first=source[i]; // Run origin.
                if(first.Basalt || source[i+1].Basalt)
                {
                    line.Add(first);
                    i++;
                    continue;
                }
                int end=i+1; // Terminal index of the straight warm run.
                while(end<last && source[end].Segment==first.Segment &&
                      !source[end+1].Basalt)end++;
                Station finish=source[end]; // Shared terminal profile.
                float length=V.Distance(first.Edge,finish.Edge); // Run length, m.
                float e0=ChartedWater.EN(first.Edge).X; // Initial chart easting, m.
                float e1=ChartedWater.EN(finish.Edge).X; // Final chart easting, m.
                bool close=ring || (Max(e0,e1)>=60 && Min(e0,e1)<=1770); // Near reach.
                float pitch=ring?5.72f:close?5.58f:6.34f; // Mean slab spacing, m.
                int count=MaxI(1,(int)Round(length/pitch)); // Number of slabs.
                float span=length/count; // Actual mean slab spacing, m.
                var cut=new float[count+1]; // Fracture centre coordinates, m.
                var half=new float[count+1]; // Fracture half-widths, m.
                cut[count]=length;
                for(int j=1;j<count;j++) // j is an interior fracture.
                {
                    float jitter=Min(.61f,Max(0,(6.95f-span)*.46f)); // Joint irregularity, m.
                    cut[j]=j*span+jitter*R(serial+j,2101);
                    half[j]=.16f+.125f*H(serial+j,2102);
                }
                V rate=(finish.In-first.In)/Max(.01f,length); // Guide change per metre.
                int group=0,remaining=0; // Buttress group and remaining slab count.
                bool bay=H(serial,2103)>.63f; // Initial recessed group flag.

                for(int j=0;j<count;j++) // j is a complete slab.
                {
                    int id=serial+j; // Slab variation identifier.
                    if(remaining==0)
                    {
                        if(j>0)bay=!bay;
                        group=id;
                        remaining=bay?2+(int)(2*H(group,2104)):
                                      3+(int)(5*H(group,2105));
                    }
                    remaining--;
                    float broad=bay?3.85f+4.13f*H(group,2106):
                                .17f+.61f*H(group,2107); // Buttress setback, m.
                    float step=((id&1)==0?-.52f:.52f)+
                               1.05f*R(id,2108); // Persistent slab offset, m.
                    float left=cut[j]+half[j],right=cut[j+1]-half[j+1]; // Slab bounds, m.
                    int hollow=serial+j/2; // Two-slab spall group.

                    // s is an existing or inserted profile.
                    // joint is its fracture index or minus one for a slab interior.
                    void Shape(Station s,int joint)
                    {
                        s.Slab=id;
                        s.Hollow=hollow;
                        s.Relief=broad;
                        s.Step=step;
                        s.Recess=bay?1:0;
                        s.GuideRate=rate;
                        s.JointId=joint<0?0:serial+joint;
                        s.JointQ=joint<0?s.Along:first.Along+cut[joint];
                    }

                    // d is run chainage, m. joint is the shared fracture index.
                    void Insert(float d,int joint)
                    {
                        float u=d/length; // Fraction along the chart segment.
                        V edge=V.Lerp(first.Edge,finish.Edge,u); // Shore point, m.
                        V near=V.Lerp(first.Near,finish.Near,u); // Inland guide, m.
                        var s=new Station{
                            Edge=edge,Near=near,Far=V.Lerp(first.Far,finish.Far,u),
                            In=(near-edge)/Shoulder,Along=first.Along+d,
                            D=first.D+d,Width=first.Width,Seed=extra++,
                            Segment=first.Segment,Island=ring,Loop=first.Loop,
                            Wall=1,Cold=0,Bay=0
                        }; // New warm station.
                        DescribeWarm(s);
                        Shape(s,joint);
                        line.Add(s);
                    }

                    if(j==0)
                    {
                        Shape(first,-1);
                        line.Add(first);
                    }
                    else Insert(left,j);
                    if(close && right-left>5.42f)
                        Insert(Mix(left,right,.5f+.055f*R(id,2109)),-1);
                    if(j+1<count)Insert(right,j+1);
                    else Shape(finish,-1);
                }
                serial+=count+19;
                i=end;
            }
            line.Add(source[last]);
            int n=ring?line.Count-1:line.Count; // Unique profile count.
            var crown=new float[n]; // Filtered crest elevations, m.
            var rim=new float[n]; // Filtered rock contact elevations, m.
            var depth=new float[n]; // Filtered rim setbacks, m.
            var back=new float[n]; // Filtered inland crest setbacks, m.

            // i is a possibly wrapped profile index.
            int Index(int i)=>ring?(i%n+n)%n:MaxI(0,MinI(n-1,i));

            for(int i=0;i<n;i++) // i is a warm crest sample.
            {
                Station s=line[i]; // Current profile.
                if(s.Basalt)continue;
                float total=0,high=0,low=0,cut=0; // Weight and weighted elevations and incision, m.
                for(int j=-10;j<=10;j++) // j is a neighbouring profile offset.
                {
                    int k=Index(i+j); // Neighbour index.
                    Station p=line[k]; // Neighbouring profile.
                    if(p.Basalt)continue;
                    float d=Abs(s.Along-p.Along); // Shore separation, m.
                    if(ring)d=Min(d,s.Loop-d);
                    float w=1-Ease(0,ring?10.5f:13.5f,d); // Smoothing weight.
                    high+=w*p.Crown;
                    low+=w*(p.Crown-p.Fringe);
                    cut+=w*(p.Gully+.27f*p.Chute);
                    total+=w;
                }
                total=Max(.01f,total);
                crown[i]=Mix(s.Crown,high/total,ring?.72f:.91f);
                rim[i]=Mix(s.Crown-s.Fringe,low/total,ring?.66f:.89f);
                float room=Flat(s.Near-s.Edge).Length()-1.15f; // Physical guide limit, m.
                float incision=cut/total; // Smoothed gully incision, m.
                float baseD=ring?6.1f+incision:
                            11.6f+.65f*incision; // Mean upper wall setback, m.
                float bend=1.14f*CoastField(s,23,2110)+
                           .58f*CoastField(s,9,2111); // Rim plan variation, m.
                float rise=Max(2.8f,crown[i]-rim[i]); // Turf elevation gain, m.
                depth[i]=Max(3.6f,Min(room-rise*.91f-1,baseD+bend));
                back[i]=Min(room,depth[i]+Max(4.4f,rise*
                        (ring?1.24f:1.32f)+.63f*CoastField(s,17,2112)));
                s.Fan=0;
                s.FanWidth=0;
                s.FanWeight=0;
            }

            // x is a sampled profile field. slope is its maximum change per metre.
            void LimitSlope(float[] x,float slope)
            {
                for(int pass=0;pass<3;pass++) // pass is a bidirectional relaxation.
                for(int side=0;side<2;side++) // side selects the sweep direction.
                for(int j=0;j<n;j++) // j is the sweep position.
                {
                    int i=side==0?j:n-1-j; // Current profile index.
                    int k=Index(i+(side==0?-1:1)); // Previously limited profile.
                    if(i==k || line[i].Basalt || line[k].Basalt)continue;
                    float d=V.Distance(line[i].Edge,line[k].Edge); // Horizontal separation, m.
                    x[i]=Max(x[k]-slope*d,Min(x[k]+slope*d,x[i]));
                }
            }

            LimitSlope(crown,.385f);
            LimitSlope(rim,.49f);
            LimitSlope(depth,.45f);
            LimitSlope(back,.38f);
            for(int i=0;i<n;i++) // i is a finished crest profile.
            {
                Station s=line[i]; // Current warm profile.
                if(s.Basalt)continue;
                s.Crown=crown[i];
                float room=Flat(s.Near-s.Edge).Length()-1.05f; // Available plan distance, m.
                s.BackDepth=Min(room,back[i]);
                s.RimDepth=Min(depth[i],s.BackDepth-2.4f);
                s.Fringe=Max(1.3f,Min(crown[i]-rim[i],
                             .97f*(s.BackDepth-s.RimDepth)));
            }

            var selected=new List<int>(); // Major rockfall gully indices.
            int quota=ring?2:3; // Maximum fan count on this landmass.
            for(int j=0;j<quota;j++) // j is a ranked gully.
            {
                int best=-1; // Winning drainage profile index.
                float score=7.3f; // Minimum useful incision score, m.
                for(int i=0;i<n;i++) // i is a candidate gully mouth.
                {
                    Station s=line[i]; // Candidate profile.
                    if(s.Basalt || !CloseWarm(s) || s.D<17 ||
                       s.Width-s.D<17 || s.Gully<7.3f)continue;
                    bool free=true; // Candidate separation flag.
                    for(int k=0;k<selected.Count;k++) // k is an earlier gully.
                        if(V.Distance(s.Edge,line[selected[k]].Edge)<105)free=false;
                    for(int k=-6;k<=6 && free;k++) // k is a nearby contact offset.
                        if(line[Index(i+k)].Basalt)free=false;
                    if(!free)continue;
                    float rank=s.Gully+.14f*Channel(s,.24f,false)+
                               .28f*CoastField(s,11,2113); // Persistent gully score, m.
                    if(rank>score){score=rank;best=i;}
                }
                if(best<0)break;
                selected.Add(best);
                Station centre=line[best]; // Winning gully axis.
                float width=11.2f+3.8f*H(centre.Seed,2114); // Fan half-width, m.
                float height=Min(8.4f,.52f*centre.Gully); // Fan head rise, m.
                for(int i=0;i<n;i++) // i is a possible fan station.
                {
                    Station s=line[i]; // Current profile.
                    if(s.Basalt || s.Segment!=centre.Segment)continue;
                    float x=Abs(s.Along-centre.Along)/width; // Relative fan radius.
                    if(x>=1)continue;
                    float round=Max(0,1-x*x); // Rounded fan footprint fraction.
                    float weight=round*Sqrt(round); // Fan thickness fraction.
                    s.FanWeight=weight;
                    s.Fan=height*weight;
                    s.FanWidth=(5.2f+.61f*centre.Gully)*round;
                }
            }
            return line;
        }

        // side selects the north or south harbour return.
        static List<Station> Returns(int side)
        {
            float sign=side==0?1:-1; // Northing direction sign.
            V centre=P(93,LightN+sign*60); // Interior mass centre, m.

            // e is chart easting, m. offset is distance from the gap axis, m.
            V At(float e,float offset)=>P(e,LightN+sign*offset);

            V[] plan=side==0?
                new V[]{
                    At(49,24),At(66,20.8f),At(83,20.1f),At(99,22.4f),
                    At(114,26.2f),At(126,31.4f),At(136,37.7f),
                    At(142.2f,44.6f),At(145.5f,52.5f),At(146,61.3f),
                    At(143.5f,71),At(139,85),At(131,101),
                    At(112,111),At(84,112),At(57,103),
                    At(42,83),At(39,53)
                }:
                new V[]{
                    At(49,24),At(66,20.3f),At(83,20.8f),At(99,22.1f),
                    At(114,26.8f),At(125,31.7f),At(132,37.4f),
                    At(135.4f,43.6f),At(136.2f,49.7f),At(137.8f,58),
                    At(136,70),At(130,86),At(118,101),
                    At(100,110),At(79,110),At(56,101),
                    At(41,81),At(39,52)
                }; // Return perimeter, m.
            if(side==0)Array.Reverse(plan);
            var result=new List<Station>(); // Closed return stations.
            float along=0; // Perimeter chainage, m.
            int seed=17000+side*2000; // Variation index.
            for(int i=0;i<plan.Length;i++) // i is a perimeter segment.
            {
                V a=plan[i],b=plan[(i+1)%plan.Length]; // Segment endpoints, m.
                float length=V.Distance(a,b); // Segment length, m.
                V mid=ChartedWater.EN((a+b)*.5f); // Chart midpoint, m.
                float buried=Ease(76,102,Abs(mid.Z-LightN))*
                             (1-Ease(116,139,mid.X)); // Buried fraction.
                int count=MaxI(1,(int)Ceiling(length/Mix(1.84f,5.5f,buried))); // Intervals.
                for(int k=0;k<count;k++) // k is a segment subdivision.
                {
                    float t=(float)k/count; // Segment fraction.
                    V p=V.Lerp(a,b,t); // Perimeter point, m.
                    V en=ChartedWater.EN(p); // Chart coordinates, m.
                    float q=along+length*t; // Perimeter chainage, m.
                    float off=Abs(en.Z-LightN); // Gap offset, m.
                    float back=Max(Ease(80,108,off)*(1-Ease(117,140,en.X)),
                                   Ease(64,40,en.X)*Ease(27,60,off)); // Buried fraction.
                    float rear=Max(Ease(70,103,off)*(1-Ease(119,144,en.X)),
                                   Ease(81,44,en.X)); // Rear skyline weight.
                    float step=Ease(72,78,en.X)*(1-Ease(98,104,en.X)); // Inner bay fraction.
                    float second=Ease(47,54,off)*(1-Ease(70,77,off)); // Outer bay fraction.
                    float bay=Max(step,second); // Combined bay fraction.
                    float h=75.2f-8.6f*Ease(85,76,en.X)
                           -7.3f*Ease(74,84,off)+1.9f*Field(q/72,side+405)
                           +.31f*Field(q/8,side+402)+.16f*R(seed,404)-4.6f*bay; // Crest, m.
                    h=Mix(h,15+1.4f*Field(q/22,406),back);
                    h=Min(h,Mix(84,34+3.2f*Region(p,21,4091),rear));
                    float set=5.9f+8.5f*bay+.19f*Field(q/8,407); // Backing setback, m.
                    V guide=V.Lerp(p,centre,.71f); // Inland guide, m.
                    result.Add(new Station{
                        Edge=p,Near=guide,Far=centre,In=(guide-p)/Shoulder,
                        Along=q,D=length*t,Width=length,Segment=i,
                        Cold=1,Bay=1,Wall=1,Crown=h,Set=set,Basalt=true,
                        Join=h*(.508f+.04f*Field(q/64,408))+.17f*R(seed,409)-1.3f*bay,
                        Seed=seed++,Return=true,Back=back,Rear=rear,
                        Fringe=1.3f+3.6f*Ease(-.6f,.6f,Field(q/8,410))+rear*17,
                        Corner=Ease(.71f,.98f,bay)
                    });
                }
                along+=length;
            }
            result.Add(result[0]);
            return result;
        }

        // a,b are terrain samples. t is an interpolation fraction.
        static Sample Blend(Sample a,Sample b,float t)
        {
            return new Sample{
                Point=V.Lerp(a.Point,b.Point,t),
                Normal=Unit(V.Lerp(a.Normal,b.Normal,t),Y),
                Sod=Mix(a.Sod,b.Sod,t),Wet=Mix(a.Wet,b.Wet,t),
                Dye=Mix(a.Dye,b.Dye,t),Fresh=Mix(a.Fresh,b.Fresh,t),
                LipWeight=Mix(a.LipWeight,b.LipWeight,t),
                U=Mix(a.U,b.U,t),Vv=Mix(a.Vv,b.Vv,t),
                Warm=a.Warm && b.Warm
            };
        }

        // a,b are opposing sides of a vegetation contour.
        static Sample Crossing(Sample a,Sample b)
        {
            if(a.Sod<0)(a,b)=(b,a);
            Sample p=Blend(a,b,Sat(a.Sod/(a.Sod-b.Sod))); // Shared intersection.
            p.Sod=0;
            return p;
        }

        // s is a material key. a,b,c are ordered samples.
        // hill selects continuous inland terrain shading.
        void Skin(string s,Sample a,Sample b,Sample c,bool hill)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Face normal.
            bool turf=s==Grass || s==Lip; // Grass-bearing surface flag.
            bool warm=a.Warm && b.Warm && c.Warm; // Warm surface mapping flag.
            float weight=hill?.94f:warm?turf?.76f:.245f:turf?.57f:.17f; // Shared normal weight.

            // p is a shading sample. Result is the blended unit normal.
            V Shade(Sample p)
            {
                float w=weight; // Shared normal contribution.
                if(warm && !turf)w=Mix(.245f,.155f,Sat(p.LipWeight));
                return Unit(V.Lerp(n,p.Normal,w),n);
            }

            // p is a surface sample. Result is texture coordinates, repeats.
            UV Map(Sample p)
            {
                if(warm)
                {
                    if(turf)return Project(p.Point,n,s)*1.83f;
                    if(Abs(n.Y)>.72f)return StoneUV(p.Point,n,s);
                    float k=Scale(s); // Physical repeat width, m.
                    return new UV(p.U+.064f*Sin(p.Vv*.29f),
                                  p.Vv-.047f*p.U+.13f*Sin(p.U*.18f))/k;
                }
                return turf?Project(p.Point,n,s)*(hill?2.18f:2.52f):StoneUV(p.Point,n,s);
            }

            if(nesting!=0 && !turf && s!=Tide && s!=Moss && s!=Joint &&
               n.Y>-.38f && n.Y<.32f)
            {
                Sample l=a,r=b,u=c; // Rotated candidate samples.
                if(r.Point.Y<l.Point.Y && r.Point.Y<=u.Point.Y)
                    (l,r,u)=(r,u,l);
                else if(u.Point.Y<l.Point.Y)
                    (l,r,u)=(u,l,r);
                float height=Min(r.Point.Y,u.Point.Y)-l.Point.Y; // Available drop, m.
                float width=Flat(u.Point-r.Point).Length(); // Source edge width, m.
                float limit=nesting==1?2.15f:1.65f; // Maximum source edge tilt, m.
                if(height>1.8f && width>1.16f && width<9.5f &&
                   Abs(r.Point.Y-u.Point.Y)<limit && l.Point.Y>4.5f)
                {
                    V p=(l.Point+r.Point+u.Point)/3; // Candidate centre, m.
                    int id=(int)Floor(p.X*17)+(int)Floor(p.Z*31)*137+
                           (int)Floor(p.Y*71)*193; // Stable face identifier.
                    float chance=nesting==1?.13f:.62f; // Candidate rejection threshold.
                    if(H(id,1660)>chance)
                    {
                        runs.Add(new RunSite{
                            A=l,B=r,C=u,Mat=s,Province=nesting,Seed=id,
                            Score=H(id,1661)+.17f*Sat((height-2)/3)
                        });
                        return;
                    }
                }
            }
            T(s,a.Point,b.Point,c.Point,V.Zero,Map(a),Map(b),Map(c),
              Shade(a),Shade(b),Shade(c));
        }

        // stone and cover are material keys. a,b,c are ordered terrain samples.
        // hill selects continuous inland shading.
        void Ground(string stone,string cover,Sample a,Sample b,Sample c,bool hill)
        {
            if(activeNest==null || hill || a.Warm || b.Warm || c.Warm)
            {
                PlainGround(stone,cover,a,b,c,hill);
                return;
            }
            NestBand site=activeNest; // Current nesting strip.

            // p is an original upper basalt corner.
            // Result carries interpolation coordinates across its actual supporting bed.
            Sample Locate(Sample p)
            {
                for(int j=1;j<site.Left.Cap.Length-1;j++) // j is a cap row.
                {
                    V l=site.Left.Cap[j],r=site.Right.Cap[j]; // Corresponding edge, m.
                    if(p.Point==l)
                    {
                        p.U=-.5f;
                        p.Vv=site.Left.Cap[site.Row].Y-l.Y;
                        return p;
                    }
                    if(p.Point==r)
                    {
                        p.U=.5f;
                        p.Vv=site.Right.Cap[site.Row].Y-r.Y;
                        return p;
                    }
                }
                p.U=10;
                p.Vv=-100;
                return p;
            }

            a=Locate(a);
            b=Locate(b);
            c=Locate(c);
            if(Max(a.Vv,Max(b.Vv,c.Vv))<=0 ||
               Min(a.Vv,Min(b.Vv,c.Vv))>=site.Drop ||
               Max(a.U,Max(b.U,c.U))>1)
            {
                PlainGround(stone,cover,a,b,c,hill);
                return;
            }
            int saved=nesting; // Original nesting province.
            nesting=0;
            var pieces=new List<List<Sample>>{
                new List<Sample>{a,b,c}
            }; // Unpainted regions of this supporting triangle.

            for(int streak=0;streak<2;streak++) // streak is a runoff in the pair.
            {
                int seed=site.Seed+streak*37; // Individual stain identifier.
                float reach=Min(site.Drop-.075f,4.12f+4.71f*H(seed,2250)); // Trail length, m.
                float width=Min(site.Width*.393f,.69f+.38f*H(seed,2251)); // Source width, m.
                float centre=streak==0?-.237f:.237f; // Signed source position, strip fractions.
                float half=.5f*width/site.Width; // Source half-width, strip fractions.
                float bend=.023f*R(seed,2252); // Lateral drift, strip fractions.
                var rest=new List<List<Sample>>(); // Rock remaining after this runoff.

                // p is a projected rock sample. edge selects a stain clipping half-plane.
                float Distance(Sample p,int edge)
                {
                    float u=p.Vv/reach; // Relative downward distance.
                    float axis=centre+bend*u; // Runoff centre, strip fractions.
                    float radius=half*(1-.26f*u); // Local runoff half-width, strip fractions.
                    return edge==0?p.Vv:edge==1?reach-p.Vv:
                           edge==2?p.U-axis+radius:axis+radius-p.U;
                }

                for(int k=0;k<pieces.Count;k++) // k is an unpainted convex patch.
                {
                    List<Sample> inside=pieces[k]; // Current stain intersection.
                    for(int edge=0;edge<4 && inside.Count>=3;edge++) // edge is a clip plane.
                    {
                        var yes=new List<Sample>(); // Inside portion of the polygon.
                        var no=new List<Sample>(); // Outside portion of the polygon.
                        Sample p=inside[inside.Count-1]; // Previous polygon corner.
                        float dp=Distance(p,edge); // Previous signed clip distance.
                        for(int j=0;j<inside.Count;j++) // j is a polygon edge endpoint.
                        {
                            Sample q=inside[j]; // Current polygon corner.
                            float dq=Distance(q,edge); // Current signed clip distance.
                            if((dp>0)!=(dq>0))
                            {
                                Sample cut=dp>0?Blend(p,q,dp/(dp-dq)):
                                           Blend(q,p,dq/(dq-dp)); // Shared clipping corner.
                                yes.Add(cut);
                                no.Add(cut);
                            }
                            if(dq>0)yes.Add(q);
                            else no.Add(q);
                            p=q;
                            dp=dq;
                        }
                        if(no.Count>=3)rest.Add(no);
                        inside=yes;
                    }
                    for(int j=1;j+1<inside.Count;j++) // j is a stain fan triangle.
                    {
                        Sample p=inside[0],q=inside[j],r=inside[j+1]; // Ordered stain corners.
                        float down=(p.Vv+q.Vv+r.Vv)/(3*reach); // Mean runoff fraction.
                        if(down<.1f)
                            Skin(Chalk,p,q,r,false);
                        else
                        {
                            float phase=H(seed,2253); // Runoff texture phase, repeats.

                            // x is a stain corner. Result maps the entire streak length.
                            UV RunUV(Sample x)=>new UV(phase+x.U*site.Width/7.6f,
                                                   .96f-.82f*x.Vv/reach);

                            T(Birds,p.Point,q.Point,r.Point,V.Zero,
                              RunUV(p),RunUV(q),RunUV(r));
                        }
                    }
                }
                pieces=rest;
            }

            for(int k=0;k<pieces.Count;k++) // k is a surviving rock patch.
            {
                List<Sample> polygon=pieces[k]; // Ordered convex rock polygon.
                for(int j=1;j+1<polygon.Count;j++) // j is a supporting rock triangle.
                    PlainGround(stone,cover,polygon[0],polygon[j],polygon[j+1],false);
            }
            nesting=saved;
        }

        // p is a sample. field selects vegetation, fresh rock or mineral contours.
        static float Boundary(Sample p,int field)
        {
            switch(field)
            {
                case 0:return p.Sod;
                case 1:return p.Fresh;
                case 2:return p.Dye-.33f;
                default:return -.39f-p.Dye;
            }
        }

        // a,b straddle the selected field contour. field is the contour index.
        static Sample MineralCross(Sample a,Sample b,int field)
        {
            float x=Boundary(a,field),y=Boundary(b,field); // Signed contour values.
            if(x<y)
            {
                (a,b)=(b,a);
                (x,y)=(y,x);
            }
            float t=Sat(x/Max(.0000001f,x-y)); // Edge crossing fraction.
            Sample p=Blend(a,b,t); // Shared contour sample.
            if(field==0)p.Sod=0;
            else if(field==1)p.Fresh=0;
            else p.Dye=field==2?.33f:-.39f;
            return p;
        }

        // a,b,c are ordered warm samples. field is the initial contour index.
        void WarmTriangle(Sample a,Sample b,Sample c,int field=0)
        {
            warmFaces.Add(new WarmFace{A=a,B=b,C=c});
        }

        // s is a warm profile. p is a surface position, m.
        // u is relative elevation. shelf is exposed soil coverage.
        // lip is fracture strength. v is the surface coordinate, m.
        static Sample WarmSample(Station s,V p,float u,float shelf,float lip,float v)
        {
            float y=p.Y; // Elevation, m.
            float q=s.Along; // Alongshore coordinate, m.
            V w=p+X*(.19f*y)+Z*(.113f*y); // Inclined mineral coordinate, m.
            float pocket=Region(w,6.3f,1562)+.36f*Region(w,3.9f,1563); // Soil pocket field.
            float broad=Region(w,19,1564); // Persistent turf field.
            float rim=s.Crown-s.Fringe; // Rock edge elevation, m.
            float fringe=(y-rim-.34f+.91f*pocket+
                         .47f*CoastField(s,5.8f,1565))/1.75f; // Ragged rim mask.
            float outcrop=Ease(.23f,.76f,Region(w,8.7f,1578)+
                          .38f*Region(w,4.5f,1579)); // Turf outcrop coverage.
            float sod=fringe-2.55f*outcrop-.47f*lip; // Signed grass coverage.
            if(y<rim-2.3f)sod=-1;
            if(shelf>0)sod=Max(sod,shelf-.58f+.18f*pocket+.11f*broad);
            if(y<1.54f)sod=-1;
            float damp=Sat(.19f+.51f*s.Cut+.23f*lip+
                       .16f*Region(p,18,1580)); // Moisture fraction.
            float dye=.63f*Region(w,34,1566)+.21f*Region(w,17,1567)
                     +.12f*Region(w,8.7f,1568)-.15f*s.Cut-.15f*lip; // Mineral contour field.
            float scarCentre=.47f+.12f*Region(s.Edge,24,1570); // Relative scar centre.
            float radius=6.6f+2.7f*Region(s.Edge,19,1571); // Scar half-height, m.
            float fresh=s.Scar-.57f-.48f*Abs((u-scarCentre)*s.Crown)/
                        Max(3.3f,radius)+.13f*pocket; // Signed fresh scar contour.
            if(fresh>-.1f)sod=Min(sod,-fresh-.14f);
            return new Sample{
                Point=p,Normal=V.Zero,Sod=sod,Wet=damp,Dye=dye,Fresh=fresh,
                LipWeight=lip,U=q,Vv=v,Warm=true
            };
        }

        // s is a shared warm profile, including its original chart guides.
        static void WarmProfile(Station s)
        {
            const int count=17; // Upright wall intervals before adaptive thinning.
            const int groups=4; // Vertical fracture bands.
            float q=s.Along; // Shore chainage, m.
            float root=s.Set*Max(.01f,s.In.Length()); // Original gully root depth, m.
            float room=Flat(s.Near-s.Edge).Length()-1.05f; // Maximum inland setback, m.
            float rim=s.Crown-s.Fringe; // Bare rock contact elevation, m.
            float wave=CoastField(s,4.2f,2140); // Short wet edge variation.
            float wash=CoastField(s,9.7f,2141); // Broad wave exposure.
            float wetH=.12f+2.5f*Sat(.34f+.36f*wave+.24f*wash+
                       .3f*R(s.Seed,2142)); // High wet stain elevation, m.
            float wetD=Max(.055f,Min(1.79f,.62f+.37f*CoastField(s,6.8f,2143)+
                       .19f*s.Step+.39f*s.Recess+.14f*R(s.Seed,2144))); // Wet setback, m.
            float toeD=Max(.035f,wetD+.13f*CoastField(s,4.8f,2145)+
                       .09f*R(s.Seed,2146)); // Wet upper edge setback, m.
            s.Wet=s.RockPoint(wetD);
            s.Toe=s.RockPoint(toeD)+Y*wetH;
            s.Apron=s.Toe;
            s.Foot=s.Toe;
            if(s.FanWeight>0)
            {
                float run=Min(s.FanWidth,room*.46f); // Available fan run, m.
                float middle=.43f+.067f*CoastField(s,5.1f,2147); // Fan break fraction.
                float lift=s.Fan*(.265f+.095f*CoastField(s,7.3f,2148)); // Convex toe rise, m.
                s.Apron=s.RockPoint(toeD+run*middle)+Y*(wetH+lift);
                s.Foot=s.RockPoint(toeD+run)+Y*(wetH+s.Fan);
            }

            float bottom=s.Foot.Y; // Exposed wall origin, m.
            float foot=Flat(s.Foot-s.Edge).Length(); // Physical wall origin depth, m.
            float rise=Max(4,rim-bottom); // Upright exposure, m.
            float upper=Channel(s,1,false); // Upper gully incision, m.
            float lower=Channel(s,0,false); // Lower gully incision, m.
            float lowerD=s.Island?root:
                         1.79f+.81f*lower+.53f*CoastField(s,19,2149); // Lower wall depth, m.
            lowerD=Max(foot+.16f,lowerD);
            int last=count+Bands; // Final grass crest row.
            var rows=new Sample[last+1]; // Shared wall and turf samples.
            s.Keep=new bool[count+1];
            s.RimRow=count;
            s.Neighbours=0;
            rows[0]=WarmSample(s,s.Foot,0,0,0,bottom);
            rows[0].Sod=-1;
            rows[0].Fresh=-1;
            rows[0].LipWeight=s.FanWeight;
            s.Keep[0]=true;

            for(int j=1;j<=count;j++) // j is an upright profile row.
            {
                int band=MinI(groups-1,(j-1)/4); // Fracture band index.
                int part=(j-1)%4; // Local floor, recess, lip or boundary row.
                float a=.105f+.895f*band/groups; // Lower band height fraction.
                float b=.105f+.895f*(band+1)/groups; // Upper band height fraction.
                float phase=.5f+.5f*Sin(q*.057f+band*2.37f); // Bedding undulation.
                float lo=Mix(a,b,.18f+.09f*phase); // Spall floor height fraction.
                float drop=Min((b-lo)*.7f,
                           (2.75f+2.41f*H(s.Hollow,2150+band))/rise); // Hollow height fraction.
                float hi=lo+drop; // Inner lip height fraction.
                float lip=Min(b-.035f*(b-a),hi+.37f/rise); // Outer lip height fraction.
                float u=part==0?a:part==1?lo:part==2?hi:lip; // Shared bed height fraction.
                if(j==count)u=1;
                int chip=s.JointId!=0?s.JointId+90000:s.Seed; // Both sides of a joint break alike.
                float tear=Min(1.35f,.021f*rise)*R(chip,2170+j)+
                           .085f*rise*CoastField(s,11,2180+band); // Broken bed line, m.
                float y=bottom+rise*u; // Actual bed elevation, m.
                if(j<count)y=Max(rows[j-1].Point.Y+.3f,Min(rim-.3f*(count-j),y+tear));
                float body=Ease(0,.155f,u)*(1-Ease(.81f,1,u)); // Exposed relief envelope.
                float gully=Channel(s,u,false); // Moving main drainage depth, m.
                float chute=Channel(s,u,true)*Ease(.39f,.91f,u); // Tributary depth, m.
                float drift=.56f*(gully-Mix(lower,upper,u))+
                            .36f*(chute-s.Chute*u); // Gully wall deviation, m.
                float baseD=Mix(lowerD,s.RimDepth,u); // Base geological setback, m.
                float fracture=WarmFracture(s,band); // Coherent slab offset, m.
                bool pocket=HasPocket(s,band); // Shared spall occurrence.
                float recess=pocket && (part==1 || part==2)?
                             1.21f+1.23f*H(s.Hollow,2160+band):0; // Spall depth, m.
                float over=pocket && part==3?.23f:0; // Projecting outer lip, m.
                float arch=s.Arch*Ease(.12f,1.42f,rim-y)*
                           (1-Ease(1.5f,7.6f,rim-y)); // Arch recess coverage.
                float depth=baseD+body*(fracture+drift)+
                            (recess-over)*(s.Island?.81f:1)+
                            arch*(3.3f+1.05f*CoastField(s,7.8f,1581)); // Wall setback, m.
                if(j==1)
                {
                    float approach=s.Island?.64f:.56f; // First bed retreat fraction.
                    depth=Mix(foot,depth,approach);
                }
                depth+=body*.62f*R(s.Seed,2190+j); // Broken rock face, m.
                if(j==count)depth=s.RimDepth;
                depth=Max(.055f,Min(room-.18f,depth));
                float slip=JointSlip(s,y,u); // Shared joint wander, m.
                V p=FracturePoint(s,depth,slip,y); // Wall vertex, m.
                float dark=Max(arch,recess>0?1:0); // Recess shadow coverage.
                Sample sample=WarmSample(s,p,u,0,dark,y); // Shared rock sample.
                sample.U+=slip;
                sample.Sod=-1;
                sample.Fresh=-1;
                sample.LipWeight=dark;
                sample.Wet=Sat(.58f*s.Recess+.68f*s.Cut+.39f*dark);
                rows[j]=sample;
                s.Keep[j]=true;
            }

            for(int j=1;j<=Bands;j++) // j is a turf slope interval.
            {
                float t=(float)j/Bands; // Horizontal grass slope fraction.
                float u=j==Bands?1:.49f+.041f*CoastField(s,10.7f,2165); // Rise fraction.
                float d=Mix(s.RimDepth,s.BackDepth,t); // Physical slope setback, m.
                float y=Mix(rim,s.Crown,u); // Grass surface elevation, m.
                V p=s.RockPoint(d)+Y*y; // Shared grass vertex, m.
                float v=rim+V.Distance(rows[count].Point,p); // Surface distance, m.
                Sample sample=WarmSample(s,p,1,0,0,v); // Turf slope sample.
                float rock=Region(p,9.6f,2166)+.29f*Region(p,4.9f,2167); // Outcrop coverage.
                sample.Sod=j==Bands?1:.48f-rock+.19f*CoastField(s,9,2168);
                sample.Fresh=-1;
                rows[count+j]=sample;
            }
            s.Head=rows[count].Point;
            s.Top=rows[last].Point;
            s.Beds=rows;
        }

        // a,b,c,d are ordered patch corners, m. True selects diagonal a-c.
        static bool Diagonal(V a,V b,V c,V d)
        {
            V n0=Unit(V.Cross(b-a,c-a),Y); // First a-c triangle normal.
            V n1=Unit(V.Cross(c-a,d-a),Y); // Second a-c triangle normal.
            V n2=Unit(V.Cross(b-a,d-a),Y); // First b-d triangle normal.
            V n3=Unit(V.Cross(c-b,d-b),Y); // Second b-d triangle normal.
            float ac=V.DistanceSquared(a,c),bd=V.DistanceSquared(b,d); // Diagonal lengths squared, m2.
            float bias=.16f*(bd-ac)/Max(.01f,ac+bd); // Shorter diagonal preference.
            return V.Dot(n0,n1)+bias>=V.Dot(n2,n3);
        }

        // a,b,c are shared samples. Adds the actual double area to each vertex.
        static void Accumulate(ref Sample a,ref Sample b,ref Sample c)
        {
            V f=V.Cross(b.Point-a.Point,c.Point-a.Point); // Double area vector, square m.
            a.Normal+=f;b.Normal+=f;c.Normal+=f;
        }

        // line is the ordered land boundary. ring selects a closed coast.
        static void WarmNormals(List<Station> line,bool ring)
        {
            int last=line.Count-1; // Last profile index.
            int count=ring?last:last+1; // Unique station count.
            for(int i=0;i<count;) // i is an independent slab origin.
            {
                Station a=line[i]; // Current profile.
                if(a.Basalt || a.OriginalEdge)
                {
                    i++;
                    continue;
                }
                int end=i+1; // Exclusive slab endpoint index.
                while(end<count && !line[end].Basalt && !line[end].OriginalEdge &&
                      line[end].Slab==a.Slab)end++;
                float sum=0; // Sum of reference exposures, m.
                for(int k=i;k<end;k++) // k is a profile on this slab.
                {
                    Station p=line[k]; // Current slab profile.
                    sum+=Max(10,p.Crown-p.Fringe-p.Foot.Y-7);
                }
                float h=sum/(end-i); // Mean exposed height, m.
                int blocks=h>55?5:h>38?4:3; // Nominal block count.
                if(h>44 && h<55 && H(a.Slab,2960)>.61f)blocks=5;
                if(h>30 && h<38 && H(a.Slab,2961)>.63f)blocks=4;
                float width=end-i>1?
                    V.Distance(line[i].Edge,line[end-1].Edge):0; // Slab frontage, m.
                int group=a.Slab/4; // Approximate twenty-five metre territory.
                int chosen=group*4+(int)(4*H(group,2962)); // Selected hollow slab.
                int pocket=a.Slab==chosen && width>=3.8f &&
                           CloseWarm(a)?(int)(blocks*H(a.Slab,2963)):-1; // Hollow block index.
                for(int k=i;k<end;k++) // k is a slab member.
                {
                    Station p=line[k]; // Shared slab station.
                    p.Blocks=blocks;
                    p.SlabHeight=h;
                    p.Pocket=pocket;
                }
                i=end;
            }
            for(int i=0;i<count;i++) // i is a warm profile.
            {
                Station s=line[i]; // Current profile.
                if(!s.Basalt)BreakWarmRock(s);
            }
            for(int i=0;i<last;i++) // i is a potential joint interval.
            {
                Station a=line[i],b=line[i+1]; // Adjacent profiles.
                if(a.Basalt || b.Basalt)continue;
                TerminateJoint(a,b);
                a.SplitFoot=false;
            }
            for(int i=0;i<last;i++) // i is an initial shading interval.
            {
                Station a=line[i],b=line[i+1]; // Supporting wall profiles.
                if(!a.Basalt && !b.Basalt)WarmStrip(a,b,null);
            }
            for(int i=0;i<count;i++) // i is a shading station.
            {
                Station s=line[i]; // Shared wall profile.
                if(s.Basalt)continue;
                V outward=Unit(-s.In+Y*.11f,Y); // Fallback outward normal.
                for(int j=0;j<s.Beds.Length;j++) // j is a profile vertex.
                {
                    Sample p=s.Beds[j]; // Accumulated shading sample.
                    p.Normal=Unit(p.Normal,outward);
                    if(j>s.RimRow)p.Normal=Unit(p.Normal+Y*.42f,Y);
                    s.Beds[j]=p;
                }
            }
        }

        // s is a basalt profile. t is its tangent. room is lateral freedom, m.
        static void ColdProfile(Station s,V t,float room)
        {
            float q=s.Along; // Coastal chainage, m.
            if(s.Low)
            {
                s.Head=s.Foot;
                s.Top=s.At(24)+Y*HarbourGrade(s.At(24));
                s.Cap=new[]{s.Foot,s.Top,s.Near+Y*HarbourGrade(s.Near)};
                return;
            }
            float headD=s.Set+.53f+.28f*Field(q/39,614); // Contact backing setback, m.
            float high=Max(s.Foot.Y+.55f,s.Join); // Contact elevation, m.
            float scale=Max(.35f,s.In.Length()); // Guide displacement per metre.
            float depth=(3.43f+.33f*Field(q/9,615))/scale; // Nose projection, m.
            float lipD=Max(.23f,headD-depth); // Overhang setback, m.
            float topD=Min(34.8f,headD+8.1f+2.6f*Field(q/35,616)); // Crest setback, m.
            float height=Max(.6f,s.Crown-high); // Cap thickness, m.
            int count=s.Bay>.43f && s.Back<.63f?15:10; // Irregular cap intervals.
            if(s.Back>.76f)count=5;
            s.Head=s.At(headD)+Y*high;
            s.Top=s.At(topD)+Y*s.Crown;
            var row=new V[count+3]; // Shared irregular cap profile, m.
            row[0]=s.Head;
            row[1]=s.At(lipD)+Y*(high+Min(.34f,height*.12f));
            float previous=.34f; // Previous vertical displacement, m.
            for(int j=1;j<count;j++) // j is a fractured cap horizon.
            {
                float u=(float)j/count; // Nominal height fraction.
                float envelope=Sin(PI*u); // Interior deformation fraction.
                float baseY=high+height*u; // Undeformed elevation, m.
                float wave=2.15f*Sin(q*.31f+u*3.6f)+
                           1.42f*Field(q/7.3f+u*1.8f,617); // Sweeping fracture rise, m.
                float distort=.53f*R(s.Seed,620+j)+
                              .72f*Field(q/5.4f+j*.31f,642); // Broken fracture height, m.
                float y=baseY+envelope*(wave+distort); // Initial elevation, m.
                float gap=Min(.37f,height/(count*3)); // Minimum row separation, m.
                y=Max(high+previous+gap,Min(s.Crown-(count-j)*gap,y));
                previous=y-high;
                float v=Sat((y-high)/height); // Actual vertical fraction.
                float shear=q+.49f*y+2.3f*Sin(y*.23f+q*.051f); // Sweeping fissure, m.
                float billow=LandNoise((q+.32f*y)/11.4f,
                                      (y-.27f*q)/10.1f,643); // Large mass field.
                float lump=LandNoise(shear/4.6f,(y-.35f*q)/4.1f,644); // Broken mass field.
                float recess=Ease(.13f,.71f,
                    LandNoise((q-.51f*y)/8.2f,(y+.27f*q)/5.8f,645)); // Hollow fraction.
                float cleft=1-Ease(.025f,.21f,
                    Abs(Field((shear+1.2f*lump)/6.6f,646))); // Curved fracture fraction.
                float small=.52f*R(s.Seed,650+j); // Short chip relief, m.
                float rough=2.63f*billow+1.16f*lump+2.17f*recess+
                            .94f*cleft+small; // Combined relief, m.
                float ledge=Ease(.29f,.79f,LandNoise(q/4.1f,y/3.4f,673)); // Local lip weight.
                float d=Mix(lipD,topD,Ease(.08f,1,v))+
                        (.47f+.53f*envelope)*rough-1.27f*ledge; // Recess, m.
                d+=s.Corner*(.7f+1.22f*envelope);
                if(v>.7f)d=Min(d,topD-.35f*(1-v)); // No overhang on the skyline.
                float slip=room*(.53f*R(s.Seed,680+j)+
                           .41f*Field((q+.63f*y)/3.3f,702)); // Lateral displacement, m.
                row[j+1]=s.At(Max(.23f,Min(35.7f,d)))+t*slip+Y*y;
            }
            row[count+1]=s.Top;
            float inland=s.Crown+.73f+.47f*Field(q/15,748); // Inland grass elevation, m.
            if(s.Return)inland=s.Crown-.48f-2.1f*s.Rear;
            else if(s.Bay>.55f)inland=Min(inland,s.Crown+.38f);
            row[count+2]=s.Near+Y*inland;
            s.Cap=row;
        }

        // line is a profile list. ring selects a closed coast.
        static void Profiles(List<Station> line,bool ring)
        {
            int last=line.Count-1; // Last station index.
            int count=ring?last:last+1; // Unique station count.
            for(int i=0;i<count;i++) // i is a shared profile.
            {
                Station s=line[i]; // Current station.
                Station l=line[i==0?(ring?last-1:0):i-1]; // Previous station.
                Station r=line[i==last?last:i+1]; // Next station.
                V t=Unit(r.Edge-l.Edge,X); // Alongshore axis.
                float clearance=Min(V.Distance(s.Edge,l.Edge),V.Distance(s.Edge,r.Edge)); // Span, m.
                float room=Min(.73f,.22f*clearance); // Lateral freedom, m.
                float q=s.Along; // Coastal chainage, m.
                if(!s.Basalt)
                {
                    s.Tangent=t;
                    s.Slide=Min(.49f,.184f*clearance);
                    if(s.D<.01f || s.Width-s.D<.01f)s.Slide=0;
                    float root=s.Set*Max(.01f,s.In.Length()); // Physical foot setback, m.
                    float wear=CoastField(s,5.3f,1751); // Short wet edge field.
                    float wash=CoastField(s,11.7f,1752); // Broad wet edge field.
                    float wetD=Max(.025f,Min(1.75f,root-.12f)); // Waterline setback, m.
                    wetD=Mix(wetD,Min(wetD,.18f+.12f*H(s.Seed,1753)),s.Fall);
                    float toeD=Mix(wetD,root,.09f+.11f*H(s.Seed,1754)); // Wet ledge setback, m.
                    float wetH=Max(.5f,Min(1.5f,.97f+.29f*wear+
                               .18f*wash+.24f*R(s.Seed,1755))); // Wet rock height, m.
                    float frac=.35f+.27f*H(s.Seed,1756); // Broken bench division fraction.
                    float apronD=Mix(toeD,root,frac); // Intermediate setback, m.
                    float bench=s.Fall*(.29f+.96f*H(s.Seed,1757)); // Low ledge rise, m.
                    float baseY=wetH+.12f+bench+s.Fan; // Root elevation, m.
                    float ay=wetH+.07f+bench*(.14f+.65f*H(s.Seed,1758))+
                             s.Fan*(frac+.09f*R(s.Seed,1759)); // Broken apron height, m.
                    s.Wet=s.RockPoint(wetD);
                    s.Toe=s.RockPoint(toeD)+Y*wetH;
                    s.Apron=s.RockPoint(apronD)+Y*Max(wetH+.025f,ay);
                    s.Foot=s.At(s.Set)+Y*baseY;
                    WarmProfile(s);
                    continue;
                }
                float wave=Field(q/11,750); // Near-shore wear.
                float shelf=Ease(-.62f,.55f,Field(q/26,751)); // Ledge survival.
                float wet=Max(0,.32f+.38f*wave+.21f*R(s.Seed,752)); // Waterline recess, m.
                wet=Min(wet,s.Set*.19f);
                float toe=Mix(wet,s.Set,.16f+.12f*shelf); // First shelf break, m.
                float apron=Mix(wet,s.Set,.53f+.08f*wave); // Second shelf break, m.
                float ty=.09f+shelf*(.43f+.15f*R(s.Seed,753)); // First break elevation, m.
                float baseYCold=Max(.17f,.28f+2.1f*shelf+.27f*wave); // Foot elevation, m.
                float ayCold=Mix(ty,baseYCold,.48f); // Apron elevation, m.
                if(s.Cause>.01f)
                {
                    wet*=1-s.Cause;
                    ty=Mix(ty,.12f,s.Cause);
                    ayCold=Mix(ayCold,1.1f,s.Cause);
                    baseYCold=Mix(baseYCold,2.67f,s.Cause);
                }
                if(s.Cave!=0)
                {
                    wet=0;toe=.65f;apron=s.Set*.54f;
                    ty=.12f;ayCold=.15f;
                    baseYCold=.18f+.06f*H(s.Seed,758);
                }
                if(s.Return)
                {
                    wet=0;
                    toe=s.Set*.23f;apron=s.Set*.61f;
                    ty=.38f;ayCold=1.06f;
                    baseYCold=1.86f+.25f*shelf;
                }
                if(s.Low)
                {
                    wet=0;toe=1.7f;apron=5.4f;
                    ty=.21f;
                    ayCold=HarbourGrade(s.At(apron))*.72f;
                    baseYCold=HarbourGrade(s.At(s.Set));
                }
                s.Wet=s.At(wet);
                s.Toe=s.At(toe)+Y*Max(.04f,ty);
                s.Apron=s.At(apron)+Y*Max(.08f,ayCold);
                s.Foot=s.At(s.Set)+Y*Max(.12f,baseYCold);
                ColdProfile(s,t,room);
            }
            WarmNormals(line,ring);
        }

        // s is a warm profile. p is an apron vertex, m. u is apron fraction.
        static Sample TalusSample(Station s,V p,float u)
        {
            float floor=Ease(5.7f,12.4f,s.Gully); // Gully floor coverage.
            float pocket=Region(p,7.4f,1771)+.32f*Region(p,3.9f,1772); // Soil pocket field.
            float sod=1.16f*floor+.31f*pocket+.29f*u-1.28f; // Signed floor turf mask.
            if(p.Y<1.68f || s.Fan<2.6f)sod=-1;
            V n=Unit(Y-Unit(s.In,-Z)*.71f,Y); // Approximate slope normal.
            Sample sample=WarmSample(s,p,0,0,0,p.Y); // Apron sample.
            sample.Normal=n;
            sample.Sod=sod;
            sample.Fresh=-1;
            return sample;
        }

        // a,b are adjacent shoreline stations.
        void Shelf(Station a,Station b)
        {
            V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Shore and seaward axes.
            V l=a.Edge+Y*Bed,r=b.Edge+Y*Bed; // Submerged edge, m.
            float q=a.Along+.5f*V.Distance(a.Edge,b.Edge); // Local chainage, m.
            float damp=Field(q/8,840)+.23f*R(a.Seed,841); // Wetness field.
            bool warm=!a.Basalt && !b.Basalt; // Tuff shore flag.
            string stone=damp>.57f?Ash:damp<-.12f?Tide:Rock; // Mineral key.
            if(a.Cave!=0 || b.Cave!=0)stone=Tide;
            Q(Tide,l,r,b.Wet,a.Wet,f);
            Q(Tide,a.Wet,b.Wet,b.Toe,a.Toe,V.Zero);
            if(warm)
            {
                Sample at=TalusSample(a,a.Toe,0),bt=TalusSample(b,b.Toe,0); // Wet edge.
                Sample am=TalusSample(a,a.Apron,.5f),bm=TalusSample(b,b.Apron,.5f); // Mid apron.
                Sample af=a.Beds[0],bf=b.Beds[0]; // Shared wall foot samples.
                if(b.Along<a.Along)
                {
                    bt.U+=a.Loop;bm.U+=a.Loop;bf.U+=a.Loop;
                }
                af.Normal=Unit(af.Normal+am.Normal,Y);
                bf.Normal=Unit(bf.Normal+bm.Normal,Y);
                string foot=damp<-.57f?Ravine:damp>.47f?Rust:Brown; // Broken foot material.
                Ground(foot,Grass,at,bt,bm,false);
                Ground(foot,Grass,at,bm,am,false);
                Ground(foot,Grass,am,bm,bf,false);
                Ground(foot,Grass,am,bf,af,false);

                float fall=Max(a.Fall,b.Fall); // Rockfall supply fraction.
                float basin=Ease(4.6f,12.7f,Max(a.Gully,b.Gully)); // Gully floor weight.
                if(fall<.29f && basin<.12f)return;
                int blocks=1+(int)(3.7f*fall+3.2f*basin); // Candidate fragment count.
                for(int i=0;i<blocks;i++) // i is a rockfall fragment index.
                {
                    int seed=unchecked(1200000+a.Seed*17+i); // Warm fragment identifier.
                    float u=.065f+.87f*H(seed,843); // Alongshore fraction.
                    float v=.08f+.84f*H(seed,844); // Cross-shore fraction.
                    V water=V.Lerp(a.Wet,b.Wet,u); // Waterline anchor, m.
                    V toe=V.Lerp(a.Toe,b.Toe,u); // Wet ledge anchor, m.
                    V mid=V.Lerp(a.Apron,b.Apron,u); // Apron anchor, m.
                    V footPoint=V.Lerp(a.Foot,b.Foot,u); // Rock root, m.
                    float size=.33f+1.12f*H(seed,845); // Block radius, m.
                    V p; // Fragment centre, m.
                    if(i<2 || H(seed,846)>.42f+.43f*basin)
                    {
                        p=V.Lerp(water,toe,.09f+.54f*v);
                        p+=f*(.12f+.32f*H(seed,847));
                        p.Y-=size*(.28f+.28f*H(seed,848));
                    }
                    else
                    {
                        p=v<.5f?V.Lerp(toe,mid,2*v):
                           V.Lerp(mid,footPoint,2*v-1);
                        p.Y-=size*(.23f+.19f*H(seed,849));
                        if(basin>.51f && i>=3)size*=.64f;
                    }
                    string mat=p.Y<.26f?Tide:H(seed,850)<.17f?Ravine:
                               H(seed,851)>.72f?Rust:Brown; // Fragment mineral.
                    rubble.Add(new Rubble{P=p,T=t,F=f,Size=size,Seed=seed,Mat=mat});
                }
                return;
            }

            Q(damp>.17f?Rock:Tide,a.Toe,b.Toe,b.Apron,a.Apron,V.Zero);
            Q(stone,a.Apron,b.Apron,b.Foot,a.Foot,V.Zero);
            if(a.Return || a.Cave!=0 || b.Cave!=0 ||
               a.Cause>.05f || b.Cause>.05f || a.Low || b.Low)return;
            float cluster=Ease(-.56f,.71f,Field(q/19,842)); // Boulder grouping.
            int count=(int)(.35f+2.4f*cluster+2.7f*a.Cut+4.1f*a.Scar); // Candidate count.
            for(int i=0;i<count;i++) // i is a rooted rockfall candidate.
            {
                int seed=82000+a.Seed*11+i; // Rockfall seed.
                float u=.11f+.78f*H(seed,843); // Along-interval fraction.
                float v=.08f+.85f*H(seed,844); // Shelf fraction.
                V foot=V.Lerp(a.Foot,b.Foot,u); // Wall root, m.
                V edge=V.Lerp(a.Wet,b.Wet,u); // Water root, m.
                V p=V.Lerp(edge,foot,v); // Candidate slope position, m.
                float size=.38f+.78f*H(seed,845)+a.Scar*.68f; // Nominal radius, m.
                p.Y-=.31f*size;
                if(H(seed,846)>.76f && a.Cut<.3f && a.Scar<.2f)
                    p=edge+f*(.09f+.19f*H(seed,847))-Y*.22f;
                string mat=a.Scar>.45f?Ochre:p.Y<.67f?Tide:Rock; // Fragment material.
                rubble.Add(new Rubble{P=p,T=t,F=f,Size=size,Seed=seed,Mat=mat});
            }
        }

        // a,b are adjacent warm wall profiles.
        void WarmWall(Station a,Station b)
        {
            warmPairs.Add(new WarmPair{Left=a,Right=b});
            a.Neighbours++;
            b.Neighbours++;
            float wrap=b.Along<a.Along?a.Loop:0; // Closed island texture continuation, m.
            for(int k=0;k<2;k++) // k is an upper terrain interval.
            {
                int x=a.RimRow+k,y=b.RimRow+k; // Independent upper row indices.
                Sample l=a.Beds[x],r=b.Beds[y]; // Lower corners.
                Sample u=a.Beds[x+1],v=b.Beds[y+1]; // Upper corners.
                r.U+=wrap;
                v.U+=wrap;
                if(Diagonal(l.Point,r.Point,v.Point,u.Point))
                {
                    WarmGrass(l,r,v);
                    WarmGrass(l,v,u);
                }
                else
                {
                    WarmGrass(l,r,u);
                    WarmGrass(r,v,u);
                }
            }
        }

        // s is a station. p is a rough cap vertex, m.
        static Sample CapSample(Station s,V p)
        {
            float y=p.Y; // Elevation, m.
            float q=s.Along; // Chainage, m.
            float wet=LandNoise((q+.25f*y)/4.6f,y/3.3f,960); // Moisture field.
            float fringe=y-s.Crown+s.Fringe+.54f*wet; // Turf descent, m.
            float pocket=LandNoise((q-.31f*y)/3.5f,y/2.8f,961); // Ledge cover field.
            float sod=Max(fringe*.51f,pocket-.72f-.31f*(1-Ease(s.Join,s.Crown,y))); // Grass mask.
            if(s.Return && s.Rear>.42f)
                sod=Max(sod,2.3f*s.Rear+.48f*wet-1.08f);
            return new Sample{
                Point=p,Normal=Unit(-s.In+Y*.38f,Y),
                Sod=sod,Wet=.5f+.5f*wet
            };
        }

        // a,b,c are ordered rock samples. seed selects mineral variation.
        // top is the nearby crown elevation, m.
        void CapTriangle(Sample a,Sample b,Sample c,int seed,float top)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Face normal.
            V p=(a.Point+b.Point+c.Point)/3; // Surface centre, m.
            float field=LandNoise((p.X+.42f*p.Y+.3f*p.Z)/6.1f,
                                   (p.Z-.33f*p.Y)/5.2f,962); // Large mineral field.
            float damp=(a.Wet+b.Wet+c.Wet)/3; // Moisture fraction.
            float upper=Ease(top-21,top-3,p.Y); // Upper rock fraction.
            string mat=field<-.43f?Rock:field>.26f?Breccia:Ash; // Local mineral.
            if(n.Y<-.47f && field<.25f)mat=Joint;
            else if(n.Y>.41f && damp>.56f)mat=Moss;
            else if(upper>.39f && damp>.76f && field>.04f)mat=Moss;
            if(n.Y<-.24f)
            {
                a.Sod=-1;b.Sod=-1;c.Sod=-1;
            }
            Ground(mat,Grass,a,b,c,false);
        }

        // a,b are adjacent basalt stations.
        void UpperBasalt(Station a,Station b)
        {
            V[] left=a.Cap,right=b.Cap; // Shared upper profile edges, m.
            int lastA=left.Length-2,lastB=right.Length-2; // Exposed crest indices.
            float crown=(a.Crown+b.Crown)*.5f; // Mean crest elevation, m.
            string contact=a.Cave!=0 && a.Cave==b.Cave?Joint:
                           a.Corner+b.Corner>1.2f?Joint:Rock; // Undercut material.
            Q(contact,left[0],right[0],right[1],left[1],V.Zero);
            int i=1,j=1; // Current left and right vertices.
            while(i<lastA || j<lastB)
            {
                float x=i<lastA?(float)i/(lastA-1):2; // Next left course fraction.
                float y=j<lastB?(float)j/(lastB-1):2; // Next right course fraction.
                int seed=a.Seed*37+i*3+j; // Fracture variation index.
                Sample l=CapSample(a,left[i]),r=CapSample(b,right[j]); // Lower samples.
                if(Abs(x-y)<.0001f && i<lastA && j<lastB)
                {
                    Sample u=CapSample(a,left[i+1]),v=CapSample(b,right[j+1]); // Upper samples.
                    float ledge=V.Dot(Flat(u.Point-l.Point+v.Point-r.Point),
                                      Unit(a.In+b.In,-Z)); // Local setback, m.
                    nesting=a.Bay>.48f && a.Back<.2f && a.Rear<.35f &&
                            crown-u.Point.Y<23 && i+1<lastA &&
                            ledge<1.7f?1:0;
                    if(H(seed,831)>.5f)
                    {
                        CapTriangle(l,r,v,seed,crown);
                        CapTriangle(l,v,u,seed+1,crown);
                    }
                    else
                    {
                        CapTriangle(l,r,u,seed,crown);
                        CapTriangle(r,v,u,seed+1,crown);
                    }
                    nesting=0;
                    i++;j++;
                }
                else if(x<y)
                {
                    CapTriangle(l,r,CapSample(a,left[i+1]),seed,crown);
                    i++;
                }
                else
                {
                    CapTriangle(l,r,CapSample(b,right[j+1]),seed,crown);
                    j++;
                }
            }
        }

        // a,b are basalt endpoints. run identifies the connected coastline.
        void LowerBasalt(Station a,Station b,int run)
        {
            if(a.Cave!=0 && a.Cave==b.Cave)
            {
                Vault vault=null; // Matching excavation.
                for(int i=0;i<vaults.Count;i++) // i is a registered excavation.
                    if(vaults[i].Id==a.Cave)vault=vaults[i];
                if(vault==null)
                {
                    vault=new Vault{Id=a.Cave};
                    vaults.Add(vault);
                    vault.Line.Add(a);
                }
                vault.Line.Add(b);
                return;
            }
            V t=Unit(Flat(b.Foot-a.Foot),X); // Actual stepped-wall tangent.
            V f=V.Cross(t,Y); // Seaward normal.
            float w=Flat(b.Foot-a.Foot).Length(); // Actual wall width, m.
            if(w<.13f || Max(a.Back,b.Back)>.76f ||
               Min(a.Head.Y,b.Head.Y)<5)
            {
                Q(Rock,a.Foot,b.Foot,b.Head,a.Head,V.Zero);
                return;
            }
            fronts.Add(new Front{
                A=a.Foot,B=b.Foot,C=a.Head,D=b.Head,
                T=t,F=f,L=a.Edge,R=b.Edge,W=w,Gate=(a.Bay+b.Bay)*.5f,
                Corner=(a.Corner+b.Corner)*.5f,Seed=a.Seed,Run=run,
                Jamb=a.Cave!=0 || b.Cave!=0
            });
        }

        // vault is an ordered opening in a straight chart segment.
        void Excavate(Vault vault)
        {
            List<Station> line=vault.Line; // Ordered opening profiles.
            int n=line.Count,last=n-1; // Profile count and last profile index.
            if(n<3)return;
            V t=Unit(Flat(line[last].Head-line[0].Head),X); // Across-mouth axis.
            V f=V.Cross(t,Y); // Seaward axis.
            float length=vault.Id==1?23.8f:vault.Id==2?21.7f:19.8f; // Excavation depth, m.
            const int steps=11; // Tunnel depth intervals.
            var roof=new V[steps+1,n]; // Shared arch vertices, m.
            var floor=new V[steps+1,n]; // Wet channel vertices, m.
            for(int j=0;j<=steps;j++) // j is a longitudinal section.
            {
                float u=(float)j/steps; // Excavation depth fraction.
                float depth=length*u; // Inland displacement, m.
                for(int i=0;i<n;i++) // i is an arch sample.
                {
                    Station s=line[i]; // Mouth station.
                    float edge=s.Opening; // Signed mouth coordinate.
                    float move=.73f*Sin(u*PI)*Sin(4.3f*u); // Tunnel meander, m.
                    float narrow=1.32f*u*edge; // Convergence, m.
                    V shift=-f*depth+t*(move-narrow); // Plan displacement, m.
                    float drop=u*(3.8f+1.4f*Abs(edge))+
                               .88f*Sin(PI*u)*R(i+vault.Id*41,j+800); // Roof relief, m.
                    roof[j,i]=s.Head+shift-Y*drop;
                    V p=s.Foot+shift; // Floor position, m.
                    if(j>0)p.Y=.16f+.13f*H(i+vault.Id*31,j+810)+.04f*Sin(u*PI);
                    floor[j,i]=p;
                }
            }
            for(int j=0;j<steps;j++) // j is a tunnel interval.
            {
                bool deep=length*j/steps>=5.6f; // Near-black interior flag.
                string shadow=deep?CaveRock:Joint; // Roof and side shade.
                for(int i=0;i<last;i++) // i is an arch interval.
                {
                    Q(shadow,roof[j,i],roof[j,i+1],roof[j+1,i+1],roof[j+1,i],-Y);
                    Q(deep?CaveRock:Tide,floor[j,i],floor[j,i+1],floor[j+1,i+1],floor[j+1,i],Y);
                }
                for(int side=0;side<2;side++) // side selects a jamb.
                {
                    int k=side==0?0:last; // Arch endpoint index.
                    V a=floor[j,k],b=floor[j+1,k]; // Lower edge, m.
                    V c=roof[j+1,k],d=roof[j,k]; // Upper edge, m.
                    V tangent=Unit(Flat(b-a),-f); // Into-cave direction.
                    if(side==1)
                    {
                        (a,b)=(b,a);
                        (c,d)=(d,c);
                        tangent=-tangent;
                    }
                    V inward=V.Cross(tangent,Y); // Visible direction into tunnel.
                    fronts.Add(new Front{
                        A=a,B=b,C=d,D=c,L=line[k].Edge,R=line[k].Edge,
                        T=tangent,F=inward,W=Flat(b-a).Length(),Gate=1,
                        Seed=75000+vault.Id*100+side*20+j,
                        Run=10+vault.Id*2+side,Jamb=true,Interior=true,Dark=deep
                    });
                }
            }
            for(int i=0;i<last;i++) // i is a rear arch interval.
                Q(CaveRock,floor[steps,i],floor[steps,i+1],
                  roof[steps,i+1],roof[steps,i],f);
        }

        // s is a coast station. Result is its visible wall boundary, m.
        static List<V> Exposed(Station s)
        {
            var result=new List<V>{s.Foot}; // Ordered wall vertices, m.
            if(s.Low)
            {
                result.Add(s.Top);
            }
            else if(s.Basalt)
            {
                for(int i=0;i<s.Cap.Length-1;i++)result.Add(s.Cap[i]); // i is a cap index.
            }
            else
            {
                for(int i=1;i<s.Beds.Length;i++) // i is a bed index.
                {
                    V p=s.Beds[i].Point; // Exposed corner, m.
                    if(V.DistanceSquared(p,result[result.Count-1])>1e-8f)result.Add(p);
                }
            }
            return result;
        }

        // a,b are profiles on opposite sides of a geological transition.
        void Transition(Station a,Station b)
        {
            List<V> left=Exposed(a),right=Exposed(b); // Shared wall edges, m.
            if(a.Low || b.Low || a.Basalt==b.Basalt)
            {
                int i=0,j=0; // Original return seam indices.
                while(i+1<left.Count || j+1<right.Count)
                {
                    float u=i+1<left.Count?(left[i+1].Y-a.Foot.Y)/
                            Max(.1f,a.Top.Y-a.Foot.Y):100; // Left height fraction.
                    float v=j+1<right.Count?(right[j+1].Y-b.Foot.Y)/
                            Max(.1f,b.Top.Y-b.Foot.Y):100; // Right height fraction.
                    string mat=(a.Low || b.Low) && Max(left[i].Y,right[j].Y)>31?
                               Grass:Breccia; // Original return seam material.
                    if(u<=v)
                    {
                        Tri(mat,left[i],right[j],left[i+1],V.Zero);
                        i++;
                    }
                    else
                    {
                        Tri(mat,left[i],right[j],right[j+1],V.Zero);
                        j++;
                    }
                }
                return;
            }
            int rows=MaxI(ContactCount(left),ContactCount(right)); // Contact height intervals.
            V[] l=ContactEdge(left,rows),r=ContactEdge(right,rows); // Matched boundary samples, m.
            float width=0; // Greatest cross-contact distance, m.
            for(int j=0;j<=rows;j++) // j is a contact height sample.
                width=Max(width,V.Distance(l[j],r[j]));
            int cols=MaxI(3,(int)Ceiling(width/1.67f)); // Cross-contact intervals.
            V outward=Unit(-a.In-b.In,Z); // Approximate seaward normal.
            V tangent=Unit(b.Edge-a.Edge,X); // Shore tangent.
            int seed=a.Seed*47+b.Seed; // Local contact identifier.
            var grid=new Sample[cols+1,rows+1]; // Shared contact samples.
            for(int j=0;j<=rows;j++) // j is a contact elevation index.
            for(int i=0;i<=cols;i++) // i is a cross-contact index.
            {
                float x=(float)i/cols,y=(float)j/rows; // Contact coordinates, fractions.
                float z=a.Basalt?x:1-x; // Warm-side coordinate, fraction.
                V p=i==0?l[j]:i==cols?r[j]:V.Lerp(l[j],r[j],x); // Base position, m.
                float border=Sin(PI*x)*Sin(PI*y); // Interior displacement envelope.
                float chip=R(seed+i*173,j+1901); // Fracture offset field.
                float seam=.55f-.31f*y+.14f*Field(p.Y/5.2f,seed+1902)+
                           .09f*Field(p.Y/2.7f,seed+1903); // Leaning contact position.
                float mineral=z-seam+.073f*chip; // Signed warm coverage.
                if(i>0 && i<cols && j>0 && j<rows)
                {
                    float fold=.61f*chip+.34f*R(seed+i*31,j/3+1904); // Relief, m.
                    float notch=.32f*(1-Ease(.015f,.17f,Abs(mineral))); // Seam recess, m.
                    p+=outward*((fold-notch)*border);
                    p+=tangent*(.13f*border*R(seed+i,j+1905));
                    p.Y+=.18f*border*R(seed+i*19,j+1906);
                }
                grid[i,j]=new Sample{
                    Point=p,Normal=outward,Sod=mineral,
                    Warm=false,Wet=.4f
                };
            }
            for(int j=0;j<rows;j++) // j is a contact height interval.
            for(int i=0;i<cols;i++) // i is a cross-contact interval.
            {
                Sample p=grid[i,j],q=grid[i+1,j]; // Lower patch corners.
                Sample u=grid[i,j+1],v=grid[i+1,j+1]; // Upper patch corners.
                string grey=H(seed+i/2,j/3+1907)>.61f?Rock:Breccia; // Dark rock key.
                string brown=H(seed+i/3,j/4+1908)>.71f?Rust:Brown; // Warm rock key.
                if(Diagonal(p.Point,q.Point,v.Point,u.Point))
                {
                    Ground(grey,brown,p,q,v,false);
                    Ground(grey,brown,p,v,u,false);
                }
                else
                {
                    Ground(grey,brown,p,q,u,false);
                    Ground(grey,brown,q,v,u,false);
                }
            }
        }

        // s is a station. Result is the first continuous inland point, m.
        static V ShoulderPoint(Station s)
        {
            if(s.Low)return s.Near+Y*HarbourGrade(s.Near);
            if(s.Basalt)return s.Cap[s.Cap.Length-1];
            float high=s.Island?IslandHigh(s.Near):MainlandHigh(s.Near); // Upland target, m.
            float distance=Flat(s.Near-s.Top).Length(); // Remaining horizontal run, m.
            float desired=Max(.72f,(high-s.Crown)*(s.Island?.79f:.58f)); // Desired rise, m.
            float rise=Min(distance*(s.Island?.73f:.62f),desired); // Shoulder rise, m.
            return s.Near+Y*(s.Crown+rise);
        }

        // p is a horizontal sample, m. Result is the lighthouse valley floor, m.
        static float LightValley(V p)
        {
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            float x=LightE-en.X,z=en.Z-LightN; // West and north offsets, m.
            float a=(z+15-.18f*x-3*Sin(x*.051f))/10.7f; // Southern fold coordinate.
            float b=(z-9+.09f*x+4.3f*Sin(x*.043f))/12.4f; // Middle fold coordinate.
            float c=(z-32-.07f*x)/13.6f; // Northern fold coordinate.
            float folds=7.6f*Exp(-a*a)+11.3f*Exp(-b*b)+6.9f*Exp(-c*c); // Fold heights, m.
            float floor=5.4f+12.7f*Ease(18,129,x)+folds+
                        2.65f*Region(p,18,1791)+1.27f*Region(p,8,1792); // Valley floor, m.
            return Mix(HarbourGrade(p),floor,Ease(17,57,x));
        }

        // s is a station. t is an inland fraction. start is shoulder elevation, m.
        static V InlandPoint(Station s,float t,float start)
        {
            float u=.59f*t+.41f*t*t; // Inland sampling fraction.
            float d=Mix(Shoulder,Reach,u); // Profile distance, m.
            V p=s.At(d); // Horizontal sample, m.
            float height; // Terrain elevation, m.
            if(s.Island)
            {
                float high=IslandHigh(p); // Analytic dome elevation, m.
                height=Mix(start,Max(start,high),Ease(0,.43f,u));
                if(u>.43f)height=Mix(height,high,Ease(.43f,.76f,u));
                if(t>=1)return Summit+Y*IslandHigh(Summit);
            }
            else if(s.Return)
            {
                float high=43.6f+2.45f*Region(p,18,526); // Rear elevation, m.
                height=Mix(start,high,Ease(0,1,u));
                if(t>=1)return s.Far+Y*(43.6f+2.45f*Region(s.Far,18,526));
            }
            else
            {
                V en=ChartedWater.EN(p); // Chart coordinates, m.
                float low=LightValley(p); // Harbour valley elevation, m.
                float bay=1-Ease(198,466,V.Distance(p,P(170,330))); // Local bay weight.
                float ridge=Mix(MainlandHigh(p),59+6*Region(p,65,536),bay); // Upland target, m.
                float offset=Abs(en.Z-LightN); // Lateral valley offset, m.
                float openGap=1-Ease(22,83,offset); // Gap influence.
                openGap*=1-Ease(112,158,en.X);
                float high=Mix(ridge,low,openGap); // Local ground target, m.
                if(s.Low)high=Mix(low,high,Ease(.26f,.91f,u));
                height=Mix(start,high,Ease(0,.36f,u));
                if(!s.Basalt && u<.33f)height=Max(start,height);
                if(s.Basalt && !s.Low && s.Bay>.35f)
                {
                    float shade=Ease(.35f,.92f,s.Bay)*(1-Ease(.29f,.87f,u)); // Crest influence.
                    float roof=start+1.6f+4.7f*Ease(.04f,.41f,u); // Grass envelope, m.
                    height=Mix(height,Min(height,roof),shade);
                }
                float rear=Ease(.78f,1,u)*(1-Ease(65,215,offset))*
                           (1-Ease(-54,101,en.X)); // Western hidden closure fraction.
                height=Mix(height,Min(height,low+3.6f),rear);
            }
            return p+Y*height;
        }

        // p is a terrain sample, m. island selects island gradients.
        static V HillNormal(V p,bool island)
        {
            const float delta=2.2f; // Derivative half-distance, m.
            float dx=island?IslandHigh(p+X*delta)-IslandHigh(p-X*delta):
                            MainlandHigh(p+X*delta)-MainlandHigh(p-X*delta); // East rise, m.
            float dz=island?IslandHigh(p+Z*delta)-IslandHigh(p-Z*delta):
                            MainlandHigh(p+Z*delta)-MainlandHigh(p-Z*delta); // North rise, m.
            return Unit(new V(-dx,2*delta,-dz),Y);
        }

        // p is a terrain point, m. n is the shared shading normal.
        // crest selects the grass-bearing rock edge.
        static Sample HillSample(V p,V n,bool crest)
        {
            float wet=Sat(.41f+.32f*Region(p,38,851)+.21f*Region(p,15,852)); // Moisture.
            float sod=n.Y-.48f+.18f*Region(p,25,853)+.12f*Region(p,8,854); // Grass mask.
            V en=ChartedWater.EN(p); // Chart position, m.
            float valley=(1-Ease(37,70,Abs(en.Z-LightN)))*
                         Ease(84,32,en.X)*Ease(-150,-84,en.X); // Folded hill weight.
            float stone=Ease(.17f,.66f,Region(p,17,1793)+.32f*Region(p,7,1794)); // Rock ribs.
            sod-=valley*stone*.72f;
            if(crest)sod=Max(.12f,sod);
            if(p.Y<.86f)sod=-1;
            return new Sample{Point=p,Normal=n,Sod=sod,Wet=wet};
        }

        // a,b,c are ordered inland terrain samples.
        void HillTriangle(Sample a,Sample b,Sample c)
        {
            V n=V.Cross(b.Point-a.Point,c.Point-a.Point); // Double area vector, square m.
            if(n.Y<0)(b,c)=(c,b);
            Ground(Brown,Grass,a,b,c,true);
        }

        // a,b,c are a crest strip. s is the originating station.
        void CrestTriangle(Sample a,Sample b,Sample c,Station s)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Surface normal.
            if(!s.Basalt && !s.Low && Abs(n.Y)<.24f)
                a.Sod=b.Sod=c.Sod=-1;
            HillTriangle(a,b,c);
            if(n.Y<0){n=-n;(b,c)=(c,b);}
            if(s.Basalt || s.Low || n.Y>.985f)return;
            a.Normal=b.Normal=c.Normal=Unit(Y*.9f-n,-Y);
            a.Point-=n*.15f;
            b.Point-=n*.15f;
            c.Point-=n*.15f;
            Ground(Brown,Grass,a,c,b,true);
        }

        // line is a complete coastline. ring selects a closed perimeter.
        void Hills(List<Station> line,bool ring)
        {
            int last=line.Count-1; // Terminal profile index.
            bool island=line[0].Island,inner=line[0].Return; // Terrain type flags.
            int rows=island?7:inner?3:8; // Original inland sampling intervals.
            var anchor=new List<int>{0}; // Sparse inland station indices.

            for(int i=0;i<last;) // i is the current inland anchor.
            {
                Station s=line[i]; // Initial terrain station.
                int stride=inner?3:island?10:s.Low?2:
                           s.Basalt?(s.Bay>.48f?4:6):
                           CloseWarm(s)?17:15; // Inland station stride.
                int k=MinI(last,i+stride); // Proposed next anchor.
                for(int j=i+1;j<k;j++) // j is an intervening geological boundary.
                {
                    if(line[j].Segment!=s.Segment || line[j].Low!=s.Low ||
                       line[j].Basalt!=s.Basalt)
                    {
                        k=j;
                        break;
                    }
                }

                if(!inner && !s.Basalt && k>i+1)
                {
                    float limit=island?23:CloseWarm(s)?43:69; // Maximum anchor spacing, m.
                    for(int j=i+1;j<k;j++) // j is a crest shape candidate.
                    {
                        Station p=line[j]; // Intermediate profile.
                        float d=V.Distance(p.Edge,s.Edge); // Distance from the anchor, m.
                        float cut=Abs(p.Gorge); // Principal gully distance, m.
                        if(d>limit || (p.Flank!=s.Flank && d>2.9f) ||
                           (cut<16 && d>4.1f) ||
                           Abs(p.GuideMove-s.GuideMove)>8.5f)
                        {
                            k=j;
                            break;
                        }
                    }
                    bool valid=false; // Ordered crest fan flag.
                    while(k>i+1 && !valid)
                    {
                        int middle=(i+k)/2; // Proposed fan division.
                        V a=ShoulderPoint(line[i]),b=ShoulderPoint(line[k]); // Anchor points, m.
                        valid=V.Cross(b-line[middle].Top,a-line[middle].Top).Y>0;
                        for(int j=i;j<k && valid;j++) // j is a crest fan edge.
                        {
                            V p=line[j].Top,q=line[j+1].Top; // Crest endpoints, m.
                            V back=j<middle?a:b; // Supporting shoulder point, m.
                            if(V.Cross(q-p,back-p).Y<=0)valid=false;
                        }
                        if(!valid)k--;
                    }
                }
                anchor.Add(k);
                i=k;
            }

            int count=anchor.Count; // Retained inland profile count.
            var grid=new Sample[count,rows+1]; // Shared terrain grid.
            var rim=new Sample[last+1]; // Full-resolution crest samples.
            for(int i=0;i<=last;i++) // i is a crest profile.
            {
                Station s=line[i]; // Current crest station.
                V n=Unit(-s.In*.32f+Y,Y); // Initial crest normal.
                if(!s.Basalt)n=Unit(s.Beds[s.Beds.Length-1].Normal+Y,Y);
                rim[i]=HillSample(s.Top,n,!s.Low);
            }
            for(int i=0;i<count;i++) // i is an inland anchor.
            {
                Station s=line[anchor[i]]; // Retained terrain station.
                V start=ShoulderPoint(s); // Shoulder position, m.
                grid[i,0]=HillSample(start,Y,!s.Low);
                for(int j=1;j<=rows;j++) // j is an inland sample index.
                {
                    V p=InlandPoint(s,(float)j/rows,start.Y); // Terrain position, m.
                    if(island && j<rows)
                    {
                        float u=(float)j/rows; // Relative summit distance.
                        float high=IslandHigh(p); // Analytic dome elevation, m.
                        float ease=Ease(.07f,.74f,u); // Dome blending fraction.
                        float climb=Mix(start.Y,high,Sat(1.48f*u)); // Shoulder rise, m.
                        p.Y=Mix(Max(start.Y,climb),high,ease);
                    }
                    grid[i,j]=HillSample(p,Y,false);
                }
            }

            // Rows 1 and 3 are the ones drawn on the island. A steep face there turns its back on the sun and shows as a black patch,
            // so the rows come down until no face there is steep, neither uphill nor along the ring.
            if(island)
            {
                for(int j=1;j<4;j+=2) // j is a drawn row.
                for(int pass=0;pass<3;pass++) // pass is a round of lowering. Three settle it.
                {
                    for(int i=0;i<count;i++) // i is an inland anchor.
                    {
                        V p=grid[i,j].Point,below=grid[i,j/2].Point; // The point and the drawn one below it, m.
                        V left=grid[i==0?count-2:i-1,j].Point,right=grid[i==count-1?1:i+1,j].Point; // Neighbours along the ring, m.
                        p.Y=Min(p.Y,Min(below.Y+.7f*Flat(p-below).Length(),
                                  Min(left.Y+.25f*Flat(p-left).Length(),right.Y+.25f*Flat(p-right).Length())));
                        grid[i,j].Point=p;
                    }
                    // The ring's last anchor is its first again, so both keep one height, or the hilltop would crack open there.
                    grid[0,j].Point.Y=grid[count-1,j].Point.Y=Min(grid[0,j].Point.Y,grid[count-1,j].Point.Y);
                }
                float top=0; // Summit height that leaves a rounded top over the lowered row, m.
                for(int i=0;i<count;i++) // i is an inland anchor.
                {
                    V p=grid[i,3].Point; // Upper drawn point, m.
                    top+=(p.Y+.42f*Flat(Summit-p).Length())/count;
                }
                for(int i=0;i<count;i++)grid[i,rows].Point.Y=Min(top,grid[i,rows].Point.Y); // i is an inland anchor.
                for(int i=0;i<count;i++) // i is an inland anchor.
                for(int j=2;j<rows;j++) // j is a row between drawn ones, put on the straight line between them.
                {
                    if(j==3)continue;
                    V low=grid[i,j<3?1:3].Point,high=grid[i,j<3?3:rows].Point; // Drawn points below and above, m.
                    V p=grid[i,j].Point; // Row position, m.
                    p.Y=Mix(low.Y,high.Y,Sat(Flat(p-low).Length()/Max(.01f,Flat(high-low).Length())));
                    grid[i,j].Point=p;
                }
            }

            for(int i=0;i<count;i++) // i is a shading anchor.
            for(int j=0;j<=rows;j++) // j is an inland shading row.
            {
                int l=i==0?(ring?count-2:0):i-1; // Prior retained station.
                int r=i==count-1?(ring?1:count-1):i+1; // Following retained station.
                Station s=line[anchor[i]]; // Terrain source.
                V p=grid[i,j].Point; // Shared terrain position, m.
                V left=s.OldLeft==null?grid[l,j].Point:s.OldLeft[j]; // Left derivative point, m.
                V right=s.OldRight==null?grid[r,j].Point:s.OldRight[j]; // Right derivative point, m.
                V along=right-left; // Alongshore difference, m.
                V front=j==0?rim[anchor[i]].Point:grid[i,j-1].Point; // Seaward point, m.
                V across=grid[i,MinI(rows,j+1)].Point-front; // Inland difference, m.
                V n=Unit(V.Cross(along,across),Y); // Geometric normal.
                if(n.Y<0)n=-n;
                if(!inner && j>0 && !s.Low)
                    n=Unit(V.Lerp(n,HillNormal(p,island),island?.61f:.34f),Y);
                if(ring && j==rows)n=Y;
                grid[i,j]=HillSample(p,n,j==0 && !s.Low);
                if(inner || (s.Basalt && s.Bay>.52f && !s.Low && j<3))
                    grid[i,j].Sod=Max(.16f,grid[i,j].Sod);
            }

            // i is an anchor index. j is the current inland row.
            int NextRow(int i,int j)
            {
                if(j>=rows)return rows+1;
                if(inner || i==0 || i==count-1)return j+1;
                if(island)return j==0?1:j==1?3:rows;
                if(line[anchor[i]].Basalt || line[anchor[i-1]].Basalt ||
                   line[anchor[i+1]].Basalt)return j+1;
                return j==0?3:rows;
            }

            for(int i=0;i<count-1;i++) // i is a terrain strip.
            {
                int first=anchor[i],finish=anchor[i+1]; // Full-resolution crest bounds.
                int middle=(first+finish)/2; // Fan division index.
                Sample a=grid[i,0],b=grid[i+1,0]; // Inland fan anchors.
                for(int k=first;k<middle;k++) // k is a left crest interval.
                    CrestTriangle(rim[k],rim[k+1],a,line[k]);
                CrestTriangle(rim[middle],b,a,line[middle]);
                for(int k=middle;k<finish;k++) // k is a right crest interval.
                    CrestTriangle(rim[k],rim[k+1],b,line[k]);

                int p=0,q=0; // Current inland row indices.
                while(p<rows || q<rows)
                {
                    int nextP=NextRow(i,p),nextQ=NextRow(i+1,q); // Next retained rows.
                    Sample l=grid[i,p],r=grid[i+1,q]; // Outer terrain vertices.
                    if(nextP<nextQ)
                    {
                        HillTriangle(l,r,grid[i,nextP]);
                        p=nextP;
                    }
                    else if(nextQ<nextP)
                    {
                        HillTriangle(l,r,grid[i+1,nextQ]);
                        q=nextQ;
                    }
                    else
                    {
                        Sample u=grid[i,nextP],v=grid[i+1,nextQ]; // Inland terrain vertices.
                        if(ring && nextP==rows)HillTriangle(l,r,u);
                        else if(Diagonal(l.Point,r.Point,v.Point,u.Point))
                        {
                            HillTriangle(l,r,v);
                            HillTriangle(l,v,u);
                        }
                        else
                        {
                            HillTriangle(l,r,u);
                            HillTriangle(r,v,u);
                        }
                        p=nextP;
                        q=nextQ;
                    }
                }
                if(!ring)
                {
                    V l=grid[i,rows].Point,r=grid[i+1,rows].Point; // Inland edge, m.
                    V outwards=Unit(V.Cross(Y,r-l),X); // Rear wall normal.
                    string mat=line[first].Bay>.15f?Grass:Ash; // Rear material.
                    Q(mat,l,r,Flat(r)+Y*Bed,Flat(l)+Y*Bed,outwards);
                }
            }

            if(ring)return;
            for(int end=0;end<2;end++) // end identifies a terminal coast cut.
            {
                int i=end==0?0:count-1; // Terminal anchor index.
                Station s=line[anchor[i]]; // Terminal station.
                V f=V.Cross(s.In,Y)*(end==0?-1:1); // Visible cut direction.
                var points=new List<V>{s.Wet}; // Ordered boundary positions, m.
                if(s.Beach!=null)
                {
                    for(int j=0;j<s.Beach.Length-1;j++) // j is a beach boundary vertex.
                        points.Add(s.Beach[j]);
                }
                else
                {
                    points.Add(s.Toe);
                    points.Add(s.Apron);
                }
                points.AddRange(Exposed(s));
                for(int j=0;j<=rows;j++) // j is an inland boundary vertex.
                    points.Add(grid[i,j].Point);
                for(int j=0;j+1<points.Count;j++) // j is a terminal cut interval.
                {
                    V a=points[j],b=points[j+1]; // Upper cut edge, m.
                    Q(Ash,a,b,Flat(b)+Y*Bed,Flat(a)+Y*Bed,f);
                }
            }
        }

        // line is the ordered coast. run identifies the connected mesh.
        void Coast(List<Station> line,int run)
        {
            bool ring=line[0].Island || line[0].Return; // Closed perimeter flag.
            if(run==0)CutInlets(line);
            int last=line.Count-1; // Final profile index.
            Profiles(line,ring);
            Dictionary<Station,NestBand> groups=run==0?NestingGroups(line):null; // Harbour ledges.
            for(int i=0;i<last;i++) // i is a coast interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                if(!a.Basalt && !b.Basalt)RockFoot(a,b);
                else Shelf(a,b);
                if(a.Low && b.Low)
                    Q(Ash,a.Foot,b.Foot,b.Top,a.Top,Y);
                else if(a.Low || b.Low)Transition(a,b);
                else if(a.Basalt && b.Basalt)
                {
                    LowerBasalt(a,b,run);
                    if(groups!=null)groups.TryGetValue(a,out activeNest);
                    UpperBasalt(a,b);
                    activeNest=null;
                }
                else if(!a.Basalt && !b.Basalt)WarmWall(a,b);
                else Transition(a,b);
                if(ring)Tri(Tide,a.Far+Y*Bed,b.Edge+Y*Bed,a.Edge+Y*Bed,-Y);
            }
            Hills(line,ring);
            if(ring)return;
            for(int i=0;i<last;) // i is a possible causeway start.
            {
                if(line[i].Cause<.999f){i++;continue;}
                int first=i; // First full bench profile.
                while(i<last && line[i].Cause>.999f)i++;
                int finish=i-1; // Last full bench profile.
                if(finish>first)
                {
                    Station a=line[first],b=line[finish]; // Bench endpoints.
                    benches.Add(new Bench{
                        A=a.Edge,B=b.Edge,C=Flat(b.Foot),D=Flat(a.Foot),
                        Id=benches.Count+1
                    });
                }
            }
        }

        // p is a world point, m. Result is signed distance outside land, m.
        static float Outside(V p)
        {
            V q=Flat(p); // Horizontal test point, m.
            float best=float.MaxValue; // Minimum signed distance, m.
            foreach(V[] polygon in NeedleSound.Map.Land) // polygon is a land boundary, m.
            {
                best=Min(best,BellWater.Gap(q,polygon));
                if(best<0)break;
            }
            return best;
        }

        // p is a proposed position, m. safe is a shore anchor, m.
        static V Confine(V p,V safe)
        {
            if(Outside(p)<=1.94f)return p;
            float lo=0,hi=1; // Admissible interpolation interval.
            for(int i=0;i<10;i++) // i is a bisection iteration.
            {
                float m=(lo+hi)*.5f; // Trial fraction.
                if(Outside(V.Lerp(safe,p,m))<1.86f)lo=m;
                else hi=m;
            }
            V q=V.Lerp(safe,p,lo); // Confined point, m.
            q.Y=p.Y;
            return q;
        }

        sealed class StepCell
        {
            internal int[] Corners; // Ordered shared lattice vertex indices.
            internal float Level; // Top elevation, m.
            internal float Score; // Grouped remnant selection rank.
            internal float Inland; // Inland fraction of bench width.
            internal int Seed; // Individual stump variation index.
            string finish; // Original terrace material key.

            internal string Mat
            {
                get
                {
                    if(finish==Tide)return Breccia;
                    return H(Seed,1951)<.74f?Ash:Breccia;
                }
                set
                {
                    finish=value;
                }
            }
        }

        struct StepEdge
        {
            internal int A,B; // Ordered perimeter vertex indices.
            internal int Owner; // First adjacent cell index.
        }

        // a,b are the upper edge, m. c,d are the lower edge, m.
        // f is the outward direction of the exposed basalt riser.
        void StepSide(V a,V b,V c,V d,V f)
        {
            string mat=Max(a.Y,b.Y)<.65f?Breccia:Ash; // Weathered medium grey stone.
            Q(mat,a,b,c,d,f);
        }

        // bench is a chart-bounded causeway plan.
        void Causeway(Bench bench)
        {
            float length=V.Distance(bench.A,bench.B); // Alongshore extent, m.
            float width=(V.Distance(bench.A,bench.D)+V.Distance(bench.B,bench.C))*.5f; // Run, m.
            int nx=MaxI(3,(int)Ceiling(length/1.09f)); // Columns across the bench.
            int nz=MaxI(3,(int)Ceiling(width/1.02f)); // Staggered polygon rows.
            int stride=2*nx+1; // Lattice vertices per row.
            int seed=91000+bench.Id*1000; // Causeway variation index.
            var points=new V[(nz+1)*stride]; // Shared plan vertices, m.
            var lift=new float[points.Length]; // Shared cap weathering, m.
            var cells=new List<StepCell>(); // Polygonal stump tops.
            var edges=new Dictionary<(int,int),StepEdge>(); // Unpaired cell edges.
            for(int j=0;j<=nz;j++) // j is a lattice row.
            for(int i=0;i<stride;i++) // i is a lattice column.
            {
                int k=j*stride+i; // Shared vertex index.
                float x=(float)i/(2*nx); // Alongshore fraction.
                float z=(float)j/nz; // Cross-shore fraction.
                if(i>0 && i<2*nx)x+=.071f*R(seed+k,851)/nx;
                if(j>0 && j<nz)
                    z+=(((i+j)&1)==0?.145f:-.145f)/nz+.054f*R(seed+k,852)/nz;
                float front=.31f+.79f*Field(x*length/3.3f,seed+31)+
                            .31f*R(seed+i,32); // Broken front setback, m.
                float irregular=front*(1-z)/Max(1,width); // Front displacement fraction.
                z=Max(0,z+irregular); // Never past the shore, where a wall stops boats.
                V a=V.Lerp(bench.A,bench.B,x),b=V.Lerp(bench.D,bench.C,x); // Guide ends, m.
                points[k]=Confine(a+(b-a)*z,a);
                lift[k]=.041f*R(seed+k,33)+.025f*Field(x*length/3.8f,seed+34);
            }
            for(int j=0;j<nz;j++) // j is a staggered polygon row.
            {
                int left=0; // First half-spacing coordinate.
                while(left<2*nx)
                {
                    int right=MinI(2*nx,left+((j&1)==1 && left==0?1:2)); // Opposite coordinate.
                    int centre=(left+right)/2; // Midpoint lattice column.
                    int a=j*stride+left,b=j*stride+right; // Seaward corners.
                    int c=b+stride,d=a+stride; // Inland corners.
                    int[] corners=right-left==2?
                        new[]{a,j*stride+centre,b,c,(j+1)*stride+centre,d}:
                        new[]{a,b,c,d}; // Shared polygon outline.
                    float x=(left+right)/(4f*nx); // Alongshore centre.
                    float z=(j+.5f)/nz; // Inland centre.
                    int id=seed+j*113+left; // Cell variation index.
                    float group=LandNoise(x*length/4.7f,z*width/4.1f,seed); // Terrace field.
                    float front=Field(x*length/5.1f,seed+36); // Terrace front variation.
                    float step=z+.055f*group+.043f*front+.017f*R(id,853); // Terrace coordinate.
                    int tier=step<.17f?0:step<.39f?1:step<.63f?2:step<.84f?3:4; // Terrace index.
                    float h=tier==0?.48f:tier==1?1.55f:tier==2?2.63f:
                            tier==3?3.68f:4.77f; // Nominal terrace height, m.
                    h+=.095f*group+.063f*R(id,854);
                    float score=LandNoise(x*length/2.34f,z*width/2.1f,seed+37)+
                                .14f*R(id,855); // Grouped survivor field.
                    if(z<.1f)score-=1.2f;
                    string mat=tier==0?Tide:z>=.3333333f?Salt:Ash; // Exposed cap material.
                    cells.Add(new StepCell{
                        Corners=corners,Level=h,Score=score,Inland=z,Seed=id,Mat=mat
                    });
                    left=right;
                }
            }

            var order=new List<int>(); // Cell indices in remnant rank order.
            for(int i=0;i<cells.Count;i++)order.Add(i); // i is a stump index.

            // a,b are candidate cell indices.
            int Compare(int a,int b)
            {
                int rank=cells[b].Score.CompareTo(cells[a].Score); // Descending rank.
                return rank!=0?rank:a.CompareTo(b);
            }
            order.Sort(Compare);
            int tall=(int)Round(cells.Count*.101f); // Raised remnant count.
            for(int i=0;i<tall;i++) // i is a surviving column rank.
            {
                StepCell cell=cells[order[i]]; // Raised column.
                cell.Level+=1.08f+1.83f*H(cell.Seed,856);
                cell.Mat=cell.Inland>.27f?Salt:Ash;
            }

            // cell is a stump. k is a shared vertex index.
            V Top(StepCell cell,int k)=>points[k]+Y*(cell.Level+lift[k]);

            for(int i=0;i<cells.Count;i++) // i is a causeway cell.
            {
                StepCell cell=cells[i]; // Current polygon.
                int[] outline=cell.Corners; // Perimeter lattice indices.
                V centre=V.Zero; // Interior fan centre, m.
                for(int j=0;j<outline.Length;j++) // j is a perimeter corner.
                    centre+=Top(cell,outline[j]);
                centre/=outline.Length;
                for(int j=0;j<outline.Length;j++) // j is a perimeter edge.
                {
                    int a=outline[j],b=outline[(j+1)%outline.Length]; // Edge indices.
                    V l=Top(cell,a),r=Top(cell,b); // First top edge, m.
                    Tri(cell.Mat,centre,l,r,Y);
                    var key=(MinI(a,b),MaxI(a,b)); // Undirected edge identifier.
                    StepEdge prior; // Earlier neighbour edge.
                    if(!edges.TryGetValue(key,out prior))
                    {
                        edges.Add(key,new StepEdge{A=a,B=b,Owner=i});
                        continue;
                    }
                    edges.Remove(key);
                    StepCell other=cells[prior.Owner]; // Neighbour polygon.
                    V u=Top(other,a),v=Top(other,b); // Other top edge, m.
                    V direction=V.Cross(Flat(r-l),Y); // Outward from current polygon.
                    if(cell.Level>other.Level)StepSide(l,r,v,u,direction);
                    else if(cell.Level<other.Level)StepSide(u,v,r,l,-direction);
                }
            }
            foreach(KeyValuePair<(int,int),StepEdge> item in edges) // item is an outside edge.
            {
                StepEdge edge=item.Value; // Boundary edge.
                StepCell cell=cells[edge.Owner]; // Boundary polygon.
                V a=Top(cell,edge.A),b=Top(cell,edge.B); // Exposed top edge, m.
                V f=V.Cross(Flat(b-a),Y); // Outward horizontal direction.
                StepSide(a,b,Flat(b)-Y*.22f,Flat(a)-Y*.22f,f);
            }
        }

        // site is an eligible ordered triangle with an upper nesting edge.
        void Deposit(RunSite site)
        {
            Sample a=site.A,b=site.B,c=site.C; // Lower apex and upper ledge samples.
            int seed=site.Seed; // Runoff variation identifier.
            const int strips=5; // Number of runoff intervals.
            var left=new Sample[strips+1]; // First runoff bank samples.
            var right=new Sample[strips+1]; // Second runoff bank samples.
            float width=V.Distance(b.Point,c.Point); // Source edge length, m.
            float x=.43f+.14f*H(seed,1803); // Runoff source fraction.
            float height=Mix(b.Point.Y,c.Point.Y,x)-a.Point.Y; // Available vertical drop, m.
            float reach=Min(.93f*height,2+4*H(seed,1801)); // Actual trail length, m.
            float baseWidth=Min(.78f*width,.33f+.56f*H(seed,1802)); // Source width, m.
            float end=Sat(reach/Max(.1f,height)); // Terminal apex fraction.
            for(int i=0;i<=strips;i++) // i is a runoff cross-section.
            {
                float u=(float)i/strips; // Runoff distance fraction.
                float t=end*u; // Apex interpolation fraction.
                float half=.5f*baseWidth/width; // Relative source half-width.
                float taper=Mix(1,.39f,u)+.085f*R(seed,1810+i); // Width multiplier.
                float bend=.16f*half*R(seed,1820+i); // Bank stagger fraction.
                float l=Max(.018f,x+bend-half*taper); // First bank source fraction.
                float r=Min(.982f,x+bend+half*taper); // Second bank source fraction.
                left[i]=Blend(Blend(b,c,l),a,t);
                right[i]=Blend(Blend(b,c,r),a,t);
            }
            for(int i=0;i<strips;i++) // i is a runoff interval.
            {
                Sample l=left[i],r=right[i]; // Upper deposit corners.
                Sample u=left[i+1],v=right[i+1]; // Lower deposit corners.
                Skin(site.Mat,b,l,u,false);
                Skin(site.Mat,c,v,r,false);
                if(i<2)
                {
                    Skin(Chalk,l,r,v,false);
                    Skin(Chalk,l,v,u,false);
                }
                else
                {
                    float phase=H(seed,1830); // Horizontal texture phase, repeats.
                    float span=baseWidth/7.6f; // Source texture width, repeats.
                    float y0=.94f-.885f*i/strips; // Upper runoff coordinate, repeats.
                    float y1=.94f-.885f*(i+1)/strips; // Lower runoff coordinate, repeats.
                    UV al=new UV(phase,y0),ar=new UV(phase+span,y0); // Upper UVs, repeats.
                    UV bl=new UV(phase,y1),br=new UV(phase+span,y1); // Lower UVs, repeats.
                    T(Birds,l.Point,r.Point,v.Point,V.Zero,al,ar,br);
                    T(Birds,l.Point,v.Point,u.Point,V.Zero,al,br,bl);
                }
            }
            Skin(site.Mat,a,b,left[strips],false);
            Skin(site.Mat,a,left[strips],right[strips],false);
            Skin(site.Mat,a,right[strips],c,false);
        }

        // Preserve the original retained rows and charge new shoreline detail to refinement.
        void Deposits()
        {
            nesting=0;
            activeNest=null;
            for(int i=0;i<runs.Count;i++) // i is a deferred original nesting triangle.
            {
                RunSite site=runs[i]; // Original uncut supporting triangle.
                Skin(site.Mat,site.A,site.B,site.C,false);
            }
            runs.Clear();

            const int beforeColumns=305400; // Pre-column ceiling, triangles.
            const int needleReserve=55920; // Eight needle allowances, triangles.
            const int worksReserve=26700; // Quay, houses and fishing works allowance, triangles.
            const int lightReserve=3600; // Lighthouse allowance, triangles.
            int caveReserve=0; // Excavation allowance, triangles.
            for(int i=0;i<vaults.Count;i++) // i is a registered excavation.
            {
                int intervals=MaxI(0,vaults[i].Line.Count-1); // Mouth interval count.
                caveReserve+=46*intervals;
            }
            int originalExtra=MaxI(0,TuffExtra-talusCost); // Previous wall allowance, triangles.
            int extra=MaxI(0,originalExtra-shoreDetailCost); // Remaining wall addition, triangles.
            int allowance=MaxI(0,beforeColumns-triangles-needleReserve-
                          worksReserve-lightReserve-caveReserve-BenchAllowance()-extra); // Original upright budget.
            var stations=new List<Station>(); // Unique warm profiles.
            var seen=new HashSet<Station>(); // Shared station membership.
            for(int i=0;i<warmPairs.Count;i++) // i is a deferred wall interval.
            {
                WarmPair pair=warmPairs[i]; // Supporting profiles.
                if(seen.Add(pair.Left))stations.Add(pair.Left);
                if(seen.Add(pair.Right))stations.Add(pair.Right);
            }

            int cost=0; // Current conservative upright triangle count.
            for(int i=0;i<stations.Count;i++) // i is a shared wall profile.
            {
                Station s=stations[i]; // Current allocation profile.
                s.SplitFoot=false;
                for(int j=1;j<=s.RimRow;j++) // j is a potential retained row.
                {
                    bool required=s.OriginalEdge || s.Neighbours!=2 ||
                                  j==s.RimRow; // Fixed boundary flag.
                    s.Keep[j]=required;
                    if(required)cost+=WarmRowCost(s,j);
                }
            }

            // s is the first profile. first,last are inclusive row indices.
            void Retain(Station s,int first,int last)
            {
                Station mate=s.Mate; // Opposing physical bank.
                int price=0; // Additional strip triangles.
                for(int j=first;j<=last;j++) // j is a member of the proposed group.
                {
                    if(!s.Keep[j])price+=WarmRowCost(s,j);
                    if(mate!=null && !mate.Keep[j])price+=WarmRowCost(mate,j);
                }
                if(cost+price>allowance)return;
                for(int j=first;j<=last;j++) // j is an accepted group member.
                {
                    s.Keep[j]=true;
                    if(mate!=null)mate.Keep[j]=true;
                }
                cost+=price;
            }

            for(int tier=0;tier<=12;tier++) // tier is a geometric importance class.
            {
                for(int pass=0;pass<2;pass++) // pass selects navigable or distant shore.
                for(int i=0;i<stations.Count;i++) // i is a candidate allocation profile.
                {
                    Station s=stations[i]; // Current shared profile.
                    if(s.OriginalEdge || s.Neighbours!=2)continue;
                    if(s.Mate!=null && s.Seed>s.Mate.Seed)continue;
                    bool close=CloseWarm(s) || (s.Mate!=null && CloseWarm(s.Mate)); // Near reach.
                    if((pass==0)!=close)continue;
                    for(int j=1;j<s.RimRow;j++) // j is an optional profile row.
                    {
                        if(s.Keep[j])continue;
                        int priority=RockPriority(s,j); // Local geometry importance.
                        if(s.Mate!=null)priority=MinI(priority,RockPriority(s.Mate,j));
                        if(priority!=tier)continue;
                        if(j>=5)
                        {
                            int part=(j-5)%6; // Row within a six-row block slot.
                            int start=j-part; // Slot origin index.
                            if(part>=4 && start+5<s.RimRow)
                            {
                                Retain(s,start+4,start+5);
                                continue;
                            }
                            if(part<4 && priority==3 && start+3<s.RimRow)
                            {
                                Retain(s,start,start+3);
                                continue;
                            }
                        }
                        Retain(s,j,j);
                    }
                }
            }

            var mesh=new TuffMesh{Pairs=warmPairs}; // Conforming original rock triangulation.
            for(int i=0;i<warmPairs.Count;i++) // i is an allocated wall interval.
                TuffStrip(mesh,i);

            int splits=extra/2; // Affordable internal shared-edge splits.
            int prior=originalExtra/2; // Previous refinement count.
            int mainland=MaxI(MinI(680,splits),
                         (int)(prior*.16f)-shoreDetailCost/2); // Remaining mainland refinements.
            mainland=MinI(mainland,splits);
            int west=MinI((int)(prior*.55f),splits-mainland); // First-approach island splits.
            int east=splits-mainland-west; // Remaining island splits.
            int used=TuffDivide(mesh,mesh.West,west); // Completed western splits.
            used+=TuffDivide(mesh,mesh.Island,east);
            used+=TuffDivide(mesh,mesh.Mainland,mainland);
            if(used<splits)used+=TuffDivide(mesh,mesh.West,splits-used);
            if(used<splits)used+=TuffDivide(mesh,mesh.Island,splits-used);
            if(used<splits)TuffDivide(mesh,mesh.Mainland,splits-used);
            TuffDraw(mesh);
            warmPairs.Clear();
        }

        // id is a geological tone group index.
        static string BasaltTone(int id)
        {
            float h=H(id,870); // Mineral composition fraction.
            return h<.17f?Joint:h<.43f?Ash:h<.94f?Rock:Breccia;
        }

        // front is a wall interval. count is the nominal shaft count.
        // The outside boundary retains the exact shared foot and contact edges.
        void Backing(Front front,int count)
        {
            int n=MaxI(2,2*count); // Number of narrow backing facets.
            var row=new V[3,n+1]; // Intermediate zigzag corners, m.
            for(int i=0;i<=n;i++) // i is a fluted backing corner.
            {
                int id=front.Seed*31+i; // Backing variation index.
                float u=(float)i/n; // Width fraction.
                if(i>0 && i<n)u+=.13f*R(id,871)/n;
                float relief=(i&1)==0?.038f+.075f*H(id,872):
                             .44f+.25f*H(id,873); // Backing flute depth, m.
                if(front.Interior)relief*=.57f;
                for(int j=0;j<3;j++) // j is a backing elevation.
                {
                    float v=j==0?.067f:j==1?.56f:.952f; // Height fraction.
                    V l=V.Lerp(front.A,front.C,v),r=V.Lerp(front.B,front.D,v); // Edge points, m.
                    V p=V.Lerp(l,r,u); // Unfluted point, m.
                    if(i>0 && i<n)
                    {
                        p+=front.F*(relief*(.88f+.12f*H(id,874+j)));
                        p+=front.T*(.061f*R(id,878+j));
                        if(j==1)p.Y+=.36f*R(id,882);
                    }
                    row[j,i]=p;
                }
            }
            string baseMat=front.Dark?CaveRock:front.Interior || front.Corner>.67f?Joint:Rock; // Backing mineral.
            Tri(baseMat,front.A,front.B,row[0,n],V.Zero);
            Tri(baseMat,row[2,0],front.D,front.C,V.Zero);
            for(int i=0;i<n;i++) // i is a backing facet.
            {
                int id=front.Seed*23+i; // Facet variation index.
                string mat=front.Dark?CaveRock:front.Interior?Joint:
                           (i&1)==0?BasaltTone(id/3):Joint; // Backing material.
                if(front.Corner>.58f && !front.Interior)mat=Joint;
                Tri(baseMat,front.A,row[0,i+1],row[0,i],V.Zero);
                Tri(mat,row[2,i],row[2,i+1],front.D,V.Zero);
                for(int j=0;j<2;j++) // j is an intermediate wall interval.
                {
                    V a=row[j,i],b=row[j,i+1]; // Lower edge, m.
                    V c=row[j+1,i+1],d=row[j+1,i]; // Upper edge, m.
                    Q(mat,a,b,c,d,V.Zero);
                }
            }
            Tri(baseMat,front.A,row[0,0],row[1,0],V.Zero);
            Tri(baseMat,front.A,row[1,0],row[2,0],V.Zero);
            Tri(baseMat,front.A,row[2,0],front.C,V.Zero);
            Tri(baseMat,front.B,front.D,row[2,n],V.Zero);
            Tri(baseMat,front.B,row[2,n],row[1,n],V.Zero);
            Tri(baseMat,front.B,row[1,n],row[0,n],V.Zero);
        }

        // p is a turf root centre, m. t,f are horizontal unit axes.
        // size is the tuft scale, m. seed identifies the clump.
        void Tuft(V p,V t,V f,float size,int seed)
        {
            V a=p-t*(size*.64f)-Y*.023f; // First root, m.
            V b=p+t*(size*.62f)-Y*.023f; // Second root, m.
            V c=p-f*(size*.52f)-Y*.034f; // Rear root, m.
            V d=p+Y*(size*(.68f+.44f*H(seed,820)))+
                t*(size*.34f*R(seed,821))+f*(size*.26f); // Tip, m.
            Tetra(H(seed,822)>.68f?Lip:Grass,a,b,c,d);
        }

        // shaft contains one scheduled column and its allocated fracture count.
        void Column(Shaft shaft)
        {
            const int sides=5; // Polygon side count.
            V a=shaft.A,b=shaft.B,t=shaft.T,f=shaft.F; // Endpoints, m, and unit axes.
            int id=shaft.Id,bundle=shaft.Bundle,index=shaft.Index; // Variation indices.
            int joints=shaft.Joints; // Cross fracture count.
            float height=shaft.Height,gate=shaft.Gate; // Survival and harbour fractions.
            float moisture=Region(a,16,652)+.29f*R(id,653)+.23f*gate; // Ledge moisture.
            bool green=!shaft.Inside && moisture>.13f && height<.96f; // Vegetated top flag.
            bool lip=green; // Terminal ledge flag.
            int rows=2*joints+2+(lip?1:0); // Section ring count.
            V[,] ring=new V[rows,sides]; // Closed section corners, m.
            float[] level=new float[rows]; // Relative section elevations.
            float full=Max(.8f,b.Y-a.Y); // Unbroken wall height, m.
            float crown=a.Y+full*height; // Cap elevation, m.
            float origin=shaft.Inside?a.Y-.42f:Min(-.42f,a.Y-3.45f); // Buried foot, m.
            float tall=Max(.5f,crown-origin); // Solid height, m.
            float freedom=shaft.Jamb?.13f:1; // Lateral movement weight.
            float lean=R(bundle,601)*Min(3.75f,full*.095f)*freedom; // Bundle lean, m.
            float bow=R(bundle,602)*Min(2.15f,full*.062f)*freedom; // Bundle bow, m.
            float bend=(.18f+.69f*H(bundle,603))*(shaft.Inside?.37f:1); // Seaward bow, m.
            float taper=.93f+.12f*H(id,604); // End width multiplier.
            float half=shaft.Width*(.56f+.105f*H(id,605)); // Shaft half-width, m.
            float relief=1.03f+.26f*H(bundle,606)
                        +((index&1)==0?.23f:-.23f)+.12f*R(id,607); // Front relief, m.
            float depth=.54f+.36f*H(id,608); // Exposed facet depth, m.
            if(shaft.Inside){relief*=.63f;depth*=.72f;}
            float left=.40f+.27f*H(id,609),right=.36f+.31f*H(id,610); // Bevel fractions.
            float skew=.12f*R(id,611); // Front skew, m.
            float tilt=.038f*R(id,612); // Section twist fraction.
            float angle=R(id,888)*20*PI/180; // Individual face turn, radians.
            V axis=t*Cos(angle)+f*Sin(angle); // Rotated section tangent.
            V face=V.Cross(axis,Y); // Rotated section front.
            level[0]=0;
            level[rows-1]=1;
            for(int j=0;j<joints;j++) // j is a cross fracture.
            {
                float h=(j+1+.32f*R(id,620+j))/(joints+1); // Joint elevation fraction.
                float gap=Min(.025f,(.044f+.079f*H(id,631+j))/tall); // Thickness fraction.
                level[1+2*j]=h-gap*.5f;
                level[2+2*j]=h+gap*.5f;
            }
            if(lip)
            {
                float drop=.17f+.24f*H(id,825); // Cap band height, m.
                level[rows-2]=Min(.995f,Max(level[rows-3]+.006f,1-Min(.88f,drop/tall)));
            }

            for(int j=0;j<rows;j++) // j is a section ring.
            {
                float h=level[j]; // Relative shaft elevation.
                float y=origin+tall*h; // Section elevation, m.
                float u=Sat((y-a.Y)/full); // Unbroken wall fraction.
                float curve=4*u*(1-u); // Bow weight.
                bool cut=j>0 && j<=2*joints && (j&1)==1; // Recessed lip flag.
                float seam=cut?.043f+.032f*H(id,640+j):0; // Fracture retreat, m.
                float scale=Mix(1,taper,h)*(cut?.959f:1); // Section scale.
                float w=half*scale; // Section half-width, m.
                float drift=lean*u+bow*curve+.09f*R(id,650)*u; // Lateral drift, m.
                V centre=Flat(V.Lerp(a,b,u))+t*drift+
                         f*(relief+bend*curve-seam)+Y*y; // Section centre, m.
                float change=tilt*curve; // Section skew fraction.
                V back=centre-face*(relief+(shaft.Inside?.64f:1.41f)+bend*curve); // Rear corner, m.
                ring[j,0]=centre-axis*w-face*(depth*.47f);
                ring[j,1]=centre-axis*(w*(left+change))+face*(depth*.53f+skew);
                ring[j,2]=centre+axis*(w*(right-change))+face*(depth*.49f-skew);
                ring[j,3]=centre+axis*w-face*(depth*.48f);
                ring[j,4]=back+axis*(w*.08f*R(id,651));
                if(!shaft.Inside && Flat(centre-shaft.Edge).LengthSquared()<23)
                {
                    for(int k=0;k<sides;k++) // k is a section corner.
                        ring[j,k]=Confine(ring[j,k],shaft.Edge);
                }
            }

            string cap=shaft.Dark?CaveRock:shaft.Inside?Joint:green?Grass:
                       moisture>-.15f?Moss:H(id,654)>.54f?Ash:Rock; // Column cap material.
            string principal=shaft.Dark?CaveRock:shaft.Inside?Joint:shaft.Tone; // Shaft mineral.
            for(int j=0;j<rows-1;j++) // j is a shaft interval.
            {
                bool joint=j<2*joints && (j&1)==1; // Cross fracture flag.
                bool fringe=lip && j==rows-2; // Terminal ledge flag.
                for(int k=0;k<sides;k++) // k is a shaft facet.
                {
                    int next=(k+1)%sides; // Wrapped corner.
                    V l=ring[j,k],r=ring[j,next]; // Lower edge, m.
                    V u=ring[j+1,k],v=ring[j+1,next]; // Upper edge, m.
                    V outward=V.Cross(Flat(r-l),Y); // Outward direction.
                    string mat=joint?Joint:k>=3?Rock:principal; // Facet material.
                    if(shaft.Inside)mat=shaft.Dark?CaveRock:Joint;
                    else if(!joint && k==0 && H(id,656)>.78f)mat=Joint;
                    if(joint && moisture>.37f && j>rows/2 && !shaft.Inside)mat=Moss;
                    if(fringe && green && k<3)mat=k==1?Grass:Moss;
                    Q(mat,l,r,v,u,outward);
                }
            }
            for(int k=1;k<sides-1;k++) // k is a cap fan interval.
            {
                Tri(cap,ring[rows-1,0],ring[rows-1,k],ring[rows-1,k+1],Y);
                Tri(Tide,ring[0,0],ring[0,k+1],ring[0,k],-Y);
            }
            if(green && H(id,828)<.57f+.33f*gate)
            {
                V p=ring[rows-1,0]*.23f+ring[rows-1,1]*.39f+
                    ring[rows-1,2]*.38f; // Root on top triangle, m.
                if(Outside(p)<1.22f)Tuft(p,t,f,.11f+.125f*H(id,829),id);
            }
        }

        // p is a rock centre, m. a,b are horizontal unit axes.
        // w,d,h are half-width, half-depth and height, m.
        // seed is a variation index. material is a surface key.
        void Boulder(V p,V a,V b,float w,float d,float h,int seed,string material)
        {
            const int count=5; // Rock side count.
            V[] lower=new V[count],upper=new V[count]; // Rock corners, m.
            float phase=Turn*H(seed,103); // Rotation, radians.
            V cap=p+Y*(h*.91f); // Upper centre, m.
            V bottom=p-Y*(h*.65f); // Lower centre, m.
            for(int i=0;i<count;i++) // i is a plan corner.
            {
                float angle=phase+Turn*i/count+.13f*R(seed,i); // Bearing, radians.
                V arm=(a*(Cos(angle)*w)+b*(Sin(angle)*d))*
                      (.82f+.18f*H(seed,i+17)); // Offset, m.
                lower[i]=bottom+arm;
                upper[i]=p+arm*(.59f+.29f*H(seed,i+25))+
                         Y*h*(.52f+.35f*H(seed,i+31));
            }
            for(int i=0;i<count;i++) // i is a solid side.
            {
                int k=(i+1)%count; // Wrapped corner index.
                V f=Flat((lower[i]+lower[k])*.5f-p); // Outward direction.
                Q(material,lower[i],lower[k],upper[k],upper[i],f);
                Tri(material,cap,upper[i],upper[k],Y);
                Tri(material,bottom,lower[k],lower[i],-Y);
            }
        }

        // front is a basalt face. seed selects a short entablature fan.
        void Fan(Front front,int seed)
        {
            V centre=V.Lerp(front.C,front.D,.5f); // Lower fan cradle, m.
            V t=front.T,f=front.F; // Wall tangent and seaward axis.
            int count=4+(int)(3*H(seed,901)); // Radial columns in the fan.
            float sign=R(seed,902)>0?1:-1; // Fan opening direction.
            for(int i=0;i<count;i++) // i is a short fan column.
            {
                float u=(i+.5f)/count-.5f; // Position across fan.
                float h=2.5f+2.2f*H(seed,i+904); // Bent column length, m.
                float width=.21f+.083f*H(seed,i+915); // Half-width, m.
                V root=centre+t*(u*1.18f)+Y*.21f+f*.63f; // Embedded root, m.
                V tip=root+Y*h+t*(sign*.88f+u*2.6f)+f*2.28f; // Upper tip, m.
                V elbow=V.Lerp(root,tip,.51f)+f*1.12f+t*(.35f*sign); // Kink, m.
                V[] axis={root,elbow,tip}; // Curved column spine, m.
                var section=new V[3,5]; // Pentagonal rings, m.
                for(int j=0;j<3;j++) // j is a fan section.
                {
                    V direction=Unit(axis[MinI(2,j+1)]-axis[MaxI(0,j-1)],Y); // Spine tangent.
                    V across=Unit(V.Cross(direction,f),t); // Cross section axis.
                    V normal=V.Cross(direction,across); // Second section axis.
                    for(int k=0;k<5;k++) // k is a polygon corner.
                    {
                        float angle=Turn*k/5+.19f*j; // Section angle, radians.
                        section[j,k]=axis[j]+width*(across*Cos(angle)+normal*Sin(angle));
                    }
                }
                for(int j=0;j<2;j++) // j is a curved segment.
                for(int k=0;k<5;k++) // k is a pentagon edge.
                {
                    int next=(k+1)%5; // Next corner index.
                    V outward=section[j,k]+section[j,next]-2*axis[j]; // Outward direction.
                    Q(i%3==0?Ash:Rock,section[j,k],section[j,next],
                      section[j+1,next],section[j+1,k],outward);
                }
                for(int k=1;k<4;k++) // k is a cap triangle.
                {
                    Tri(Rock,section[0,0],section[0,k],section[0,k+1],root-elbow);
                    Tri(Ash,section[2,0],section[2,k],section[2,k+1],tip-elbow);
                }
            }
        }

        // p is a world position, m. True on the island and the water close to it.
        static bool OnIsland(V p)=>p.X>675 && p.X<1105 && p.Z>4 && p.Z<324;

        // Schedule full-height backing first, then whole foreground shafts.
        void Columns()
        {
            if(fronts.Count==0)return;
            int entry=triangles; // Actual count before the columns.
            int free=Target-Spent; // Column budget, independent of the scenery elsewhere.
            int reserve=MinI(22100,free/7); // Talus and fan reserve, triangles.
            float demand=0; // Desired column count before allocation.
            for(int i=0;i<fronts.Count;i++) // i is a wall interval.
            {
                Front f=fronts[i]; // Current wall interval.
                demand+=f.W/(f.Interior?.83f:Mix(1.79f,1.07f,f.Gate));
            }
            float density=Min(1,Max(.36f,(free-reserve-8*fronts.Count)/
                             Max(1,demand*54))); // Available sampling fraction.
            int[] counts=new int[fronts.Count]; // Scheduled foreground counts.
            float carry=.5f; // Fractional spacing accumulator.
            for(int i=0;i<fronts.Count;i++) // i is a backing interval.
            {
                Front f=fronts[i]; // Current backing.
                float spacing=f.Interior?.83f:Mix(1.79f,1.07f,f.Gate); // Desired spacing, m.
                float factor=f.Gate>.68f?Max(.85f,density):density; // Detail retention.
                carry+=f.W*factor/spacing;
                int n=(int)Floor(carry); // Local count.
                carry-=n;
                if(f.Gate>.64f && f.W>.84f)
                    n=MaxI(n,(int)Floor(f.W/1.27f+.32f));
                if(f.Interior)n=MaxI(2,n);
                counts[i]=n;
                Backing(f,MaxI(1,n));
            }

            var jobs=new List<Shaft>(); // Complete foreground shaft specifications.
            int serial=0,remaining=0,bundle=0,index=0; // Shaft and bundle counters.
            int previous=-1,toneLeft=0,toneGroup=0; // Run and mineral group counters.
            float survival=1; // Shared surviving height fraction.
            V end=V.Zero; // Previous backing endpoint, m.
            int broken=0; // Broken foreground shaft count.

            for(int i=0;i<fronts.Count;i++) // i is a foreground interval.
            {
                Front front=fronts[i]; // Actual stepped wall.
                if(front.Run!=previous || V.DistanceSquared(front.A,end)>.09f)
                {
                    remaining=0;
                    toneLeft=0;
                }
                previous=front.Run;end=front.B;
                int n=counts[i]; // Assigned foreground column count.
                if(n<=0)continue;
                var widths=new float[n]; // Individual relative spacings.
                float total=0; // Total spacing weight.
                for(int m=0;m<n;m++) // m is a width sample.
                {
                    widths[m]=front.Gate>.6f?.84f+.32f*H(front.Seed*13+m,711):
                                             .67f+.66f*H(front.Seed*13+m,711);
                    total+=widths[m];
                }
                float start=0; // Left interval fraction.
                for(int m=0;m<n;m++) // m is a natural shaft.
                {
                    int id=210000+serial; // Stable variation index.
                    if(remaining==0)
                    {
                        bundle=id*7+31;
                        remaining=3+(int)(7*H(bundle,712));
                        index=0;
                        float loss=H(bundle,713); // Bundle loss sample.
                        survival=loss<.13f?.39f+.33f*H(bundle,714):
                                 loss<.25f?.74f+.19f*H(bundle,715):1;
                    }
                    if(toneLeft==0)
                    {
                        toneGroup=id*11+17;
                        toneLeft=1+(int)(4*H(id,716));
                    }
                    float stop=m==n-1?1:start+widths[m]/total; // Right fraction.
                    float u=(start+stop)*.5f; // Column centre fraction.
                    float w=front.W*(stop-start); // Natural spacing, m.
                    if(front.Gate>.64f && !front.Interior)w=Max(.87f,Min(1.35f,w));
                    V a=V.Lerp(front.A,front.B,u),b=V.Lerp(front.C,front.D,u); // Backing points, m.
                    V edge=V.Lerp(front.L,front.R,u); // Chart anchor, m.
                    bool lossAllowed=survival<1 && !front.Jamb &&
                                     broken+1<=(serial+1)*.29f; // Broken-height eligibility.
                    float h=lossAllowed?Max(.34f,Min(.94f,survival+
                            .043f*R(id,717)+.023f*R(id,718))):1; // Height fraction.
                    if(lossAllowed)broken++;
                    jobs.Add(new Shaft{
                        A=a,B=b,T=front.T,F=front.F,Edge=edge,
                        Width=w,Height=h,Gate=front.Gate,Id=id,Bundle=bundle,
                        Index=index,Inside=front.Interior,Jamb=front.Jamb,
                        Dark=front.Dark,Tone=BasaltTone(toneGroup)
                    });
                    if(front.Interior && !front.Dark && (m&1)==0)
                    {
                        V offset=front.F*.49f+front.T*(w*.26f); // Second jamb rank offset, m.
                        jobs.Add(new Shaft{
                            A=a+offset,B=b+offset,T=front.T,F=front.F,Edge=edge,
                            Width=w*.83f,Height=.68f+.3f*H(id,719),Gate=1,
                            Id=id+700000,Bundle=bundle,Index=index,Inside=true,
                            Jamb=true,Dark=false,Tone=Joint
                        });
                    }
                    serial++;remaining--;index++;toneLeft--;start=stop;
                }
            }

            int baseCost=0; // Unjointed column allowance, triangles.
            float weightSum=0; // Total fracture weighting.
            for(int i=0;i<jobs.Count;i++) // i is a scheduled shaft.
            {
                Shaft job=jobs[i]; // Column specification.
                float moisture=Region(job.A,16,652)+.29f*R(job.Id,653)+.23f*job.Gate; // Moisture.
                bool green=!job.Inside && moisture>.13f && job.Height<.96f; // Vegetated lip.
                baseCost+=16+(green?14:0);
                weightSum+=(.64f+.56f*job.Height+.62f*job.Gate)*
                           (.73f+.54f*H(job.Id,720));
            }
            int allowance=MaxI(0,(Target-Spent-(triangles-entry)-baseCost-reserve)/20); // Cross joint count.
            float accumulator=.5f; // Fracture rounding accumulator.
            for(int i=0;i<jobs.Count;i++) // i is an allocated shaft.
            {
                Shaft job=jobs[i]; // Current shaft.
                float weight=(.64f+.56f*job.Height+.62f*job.Gate)*
                             (.73f+.54f*H(job.Id,720)); // Fracture weight.
                accumulator+=allowance*weight/Max(.01f,weightSum);
                int joints=(int)Floor(accumulator); // Assigned fracture count.
                accumulator-=joints;
                job.Joints=MinI(5,joints);
                if(triangles+30+20*job.Joints<=Limit)Column(job);
            }

            int fans=0; // Completed twisted fans.
            for(int i=0;i<fronts.Count && fans<17;i++) // i is an entablature site.
            {
                Front f=fronts[i]; // Supporting wall.
                if(f.Interior || f.Jamb || f.W<1.2f || f.C.Y<13 ||
                   H(f.Seed,920)>.036f || triangles+156>Limit)continue;
                Fan(f,88000+f.Seed);
                fans++;
            }

            int available=MaxI(0,(Full-triangles)/20); // Complete rockfall allowance.
            const int planned=1329; // Site count before the island's foot was set back. The harbor's stones depend on it.
            int isle=0; // Island site count.
            foreach(Rubble s in rubble)if(OnIsland(s.P))isle++; // s is a rockfall site.
            int sites=rubble.Count; // Candidate site count.
            float islandShare=(float)(isle-(sites-planned))/MaxI(1,isle); // Weight that keeps the island's total of stones.
            if(sites==0)return;
            float fraction=.37f; // Site allocation accumulator.
            for(int i=0;i<sites;i++) // i is a rockfall site.
            {
                Rubble site=rubble[i]; // Current rooted candidate.
                fraction+=(float)available/planned*(OnIsland(site.P)?islandShare:1);
                int n=(int)Floor(fraction); // Assigned fragments.
                fraction-=n;
                for(int j=0;j<n && triangles+20<=Full;j++) // j is a fragment.
                {
                    int id=site.Seed+j*257; // Fragment variation index.
                    float size=site.Size*(j==0?1:.47f+.34f*H(id,921)); // Radius, m.
                    V p=site.P; // Buried fragment centre, m.
                    if(j>0)p+=site.T*(R(id,922)*1.42f)-site.F*(.27f+.86f*H(id,923));
                    float past=Outside(p)+size; // Reach of the whole stone past the shore, m.
                    if(past>0)p-=site.F*past;
                    if(Outside(p)+size>.03f)continue;
                    float angle=.65f*R(id,924); // Plan rotation, radians.
                    V t=site.T*Cos(angle)+site.F*Sin(angle); // First unit axis.
                    V f=site.F*Cos(angle)-site.T*Sin(angle); // Second unit axis.
                    Boulder(p,t,f,size,size*(.56f+.42f*H(id,925)),
                            size*(.87f+1.04f*H(id,926)),id,site.Mat);
                }
            }
        }

        // s is a charted needle. Result is the original collision sampling count.
        static int OuterCount(ChartedWater.Stack s)=>
            MaxI(18,(int)Ceiling(Turn*s.Radius/2.72f));

        // s is a charted needle. Result is its waterline outline, world m.
        public static V[] Rim(ChartedWater.Stack s)
        {
            int count=OuterCount(s)*4; // Waterline sample count.
            V[] ring=new V[count]; // Exact-radius waterline samples, m.
            for(int i=0;i<count;i++) // i is a perimeter sample.
                ring[i]=s.Point+Rad(Turn*i/count)*s.Radius;
            return ring;
        }

        // a,b are compass bearings, radians.
        static float AngleGap(float a,float b)=>Abs(Atan2(Sin(a-b),Cos(a-b)));

        // angle,axis are bearings, radians. width is angular half-width, radians.
        static float Notch(float angle,float axis,float width)=>
            1-Ease(.12f,1,AngleGap(angle,axis)/width);

        struct StackStyle
        {
            internal float A,B;      // Principal half-spans, radius fractions.
            internal float Lean;     // Crown displacement, radius fraction.
            internal float Split;    // Summit cleft depth, height fraction.
            internal float Skew;     // Cross-summit gradient, height fraction.
            internal float Bearing;  // Principal bearing, radians.
            internal float Shoulder; // Main shoulder height fraction.
            internal bool GreenTop;  // Summit grass flag.

            // a,b are plan fractions. lean is a displacement fraction.
            // split,skew are height fractions. bearing is in radians.
            // shoulder is a height fraction. grass selects summit vegetation.
            internal StackStyle(float a,float b,float lean,float split,float skew,
                                float bearing,float shoulder,bool grass)
            {
                A=a;B=b;Lean=lean;Split=split;Skew=skew;
                Bearing=bearing;Shoulder=shoulder;GreenTop=grass;
            }
        }

        static readonly StackStyle[] Styles={
            new StackStyle(.84f,.48f,.19f,.045f,.135f,.38f,.58f,false),
            new StackStyle(.81f,.72f,-.08f,.305f,.045f,1.19f,.73f,false),
            new StackStyle(.88f,.79f,.045f,.018f,.058f,2.71f,.47f,true),
            new StackStyle(.73f,.56f,-.18f,.085f,.177f,1.83f,.65f,true),
            new StackStyle(.79f,.64f,.11f,.245f,-.083f,.87f,.53f,false),
            new StackStyle(.84f,.44f,-.19f,.034f,-.151f,2.29f,.77f,false),
            new StackStyle(.88f,.73f,.035f,.055f,.092f,.13f,.42f,true),
            new StackStyle(.76f,.69f,.14f,.193f,.114f,2.97f,.67f,false)
        }; // Per-needle geological proportions and orientation.

        // x,z are local coordinates in radius fractions.
        // style identifies the crown. seed is a variation index.
        static float SummitShape(float x,float z,StackStyle style,int seed)
        {
            float valley=Abs(x+.15f*z-.065f); // Split distance, radius fraction.
            float cleft=style.Split*(1-Ease(.032f,.25f,valley)); // Cleft depth fraction.
            float blocks=.051f*LandNoise(x*4.7f,z*4.7f,seed+110)
                        +.024f*LandNoise(x*11.1f,z*11.1f,seed+111); // Crown relief.
            float scarp=.095f*Ease(.25f,.52f,z+.32f*x); // Secondary shoulder drop.
            float rim=.075f*Ease(.38f,.9f,Sqrt(x*x+z*z)); // Edge erosion fraction.
            return .935f+style.Skew*x+blocks-cleft-scarp-rim;
        }

        // a,b,c,d are tetrahedron vertices, m. s is a material key.
        void Tetra(string s,V a,V b,V c,V d)
        {
            V centre=(a+b+c+d)*.25f; // Interior point, m.
            Tri(s,a,b,c,(a+b+c)/3-centre);
            Tri(s,a,d,b,(a+d+b)/3-centre);
            Tri(s,b,d,c,(b+d+c)/3-centre);
            Tri(s,c,d,a,(c+d+a)/3-centre);
        }

        // p is a ledge contact or flight centre, m. f is a unit heading.
        // seed is a pose index. flying selects the open-wing pose.
        void Gannet(V p,V f,int seed,bool flying)
        {
            if(birdCount>=BirdLimit)return;
            V t=V.Cross(Y,f); // Wing direction.
            V o=p+Y*(flying?0:.153f); // Body centre, m.
            float bank=flying?.38f*R(seed,756):0; // Wing bank, radians.
            V span=t*Cos(bank)+Y*Sin(bank); // Banked unit span.
            V back=o-f*.38f,front=o+f*.32f+Y*(flying?.03f:.14f); // Body ends, m.
            V left=o-t*.123f+Y*.044f,right=o+t*.123f+Y*.044f; // Shoulders, m.
            V belly=o-Y*.13f; // Breast point, m.
            Tetra(Feather,back,front,left,belly);
            Tetra(Feather,back,right,front,belly);
            Tetra(Feather,left,right,front,back);
            V beak=o+f*.52f+Y*(flying?.032f:.16f); // Bill tip, m.
            Tetra(Feather,front+Y*.062f,front-t*.056f-Y*.039f,
                  front+t*.056f-Y*.039f,beak);
            for(int side=0;side<2;side++) // side selects a wing.
            {
                float sign=side==0?-1:1; // Wing direction sign.
                V arm=span*sign; // Outward wing axis.
                if(flying)
                {
                    V root=o+arm*.06f; // Wing root, m.
                    V elbow=o+arm*.61f+f*.028f+Y*.062f; // Elbow, m.
                    V tip=o+arm*.9f-f*.122f-Y*.047f; // Primary tip, m.
                    V trailing=o+arm*.48f-f*.178f+Y*.022f; // Trailing edge, m.
                    Tetra(Feather,root+f*.15f,root-f*.205f,elbow,trailing-Y*.024f);
                    Tetra(Wing,elbow,trailing-Y*.024f,tip,elbow-f*.053f-Y*.024f);
                }
                else
                {
                    V root=o+arm*.105f+f*.14f; // Folded root, m.
                    V tail=o-f*.38f+arm*.041f; // Folded primary tip, m.
                    Tetra(Wing,root,tail,o+arm*.139f-f*.11f,
                          o+arm*.081f-f*.13f+Y*.116f);
                }
            }
            birdCount++;
        }

        struct Break
        {
            internal float Angle; // Buttress centre bearing, radians.
            internal float Width; // Angular half-width, radians.
            internal float Depth; // Radial step, m.
            internal float Tilt; // Additional local rise, m per radian.
            internal int Course; // Geological course index.
            internal bool Shoulder; // Broad grass-bearing shelf flag.
            internal bool Overhang; // Undercut lip flag.
        }

        // angle is a radial bearing, radians. seed is a stack variation index.
        static float StackCrack(float angle,int seed)
        {
            float crack=0; // Maximum cleft depth, radius fraction.
            for(int k=0;k<7;k++) // k is a persistent vertical fracture.
            {
                float bearing=Turn*(k+.13f+.71f*H(seed,k+31))/7; // Bearing, radians.
                float width=.076f+.156f*H(seed,k+51); // Angular half-width, radians.
                float depth=.084f+.142f*H(seed,k+71); // Depth, radius fraction.
                crack=Max(crack,depth*Notch(angle,bearing,width));
            }
            return crack;
        }

        // s is a charted stack. seed determines the rockfall locations.
        void StackApron(ChartedWater.Stack s,int seed)
        {
            int count=OuterCount(s)*2; // Candidate apron fragments.
            for(int i=0;i<count;i++) // i is a rockfall site.
            {
                float a=Turn*(i+.26f*R(seed,i+810))/count; // Bearing, radians.
                V f=Rad(a),t=V.Cross(Y,f); // Radial and tangential axes.
                float group=LandNoise(f.X*3.8f,f.Z*3.8f,seed+811); // Rockfall grouping.
                if(H(seed,i+820)>.66f+.27f*group)continue;
                float w=.62f+.81f*H(seed,i+910); // Tangential half-width, m.
                float d=.51f+.76f*H(seed,i+1010); // Radial half-width, m.
                float h=1.03f+1.63f*H(seed,i+1110)+.39f*group; // Rock height, m.
                // Anchor radius, m. The outermost corner stays 0.02 m inside the wall that stops boats.
                float range=Min(s.Radius-.45f+.72f*H(seed,i+1210),Sqrt(s.Radius*s.Radius-w*w)-d-.02f);
                V p=s.Point+f*range-Y*.21f; // Buried rock centre, m.
                Boulder(p,t,f,w,d,h,seed*3+i,H(seed,i+1310)>.74f?Rock:Tide);
            }
        }

        // angle is a bearing, radians. style is the geological plan.
        // seed is the variation index. ray is a perimeter index.
        static float CrownRadius(float angle,StackStyle style,int seed,int ray)
        {
            V f=Rad(angle),axis=Rad(style.Bearing); // Ray and principal unit axes.
            float x=V.Dot(f,axis),z=V.Dot(f,V.Cross(Y,axis)); // Local direction components.
            float ax=Abs(x),az=Abs(z); // Absolute local components.
            float slab=Min(style.A/Max(.01f,ax),style.B/Max(.01f,az)); // Box radius fraction.
            float diagonal=.91f/(.76f*ax+.83f*az+.001f); // Clipped corner radius fraction.
            float shape=Min(.948f,Min(slab,diagonal)); // Block footprint fraction.
            float rib=.091f*LandNoise(x*4.3f,z*4.3f,seed+10)
                     +.041f*LandNoise(x*9.2f,z*9.2f,seed+11)
                     +.013f*R(seed,ray+200); // Persistent rib relief.
            float shoulder=Ease(-.37f,.53f,LandNoise(x*2.7f,z*2.7f,seed+93)); // Retreat weight.
            float cut=.11f*shoulder+.032f*H(seed,ray+300); // Crown retreat fraction.
            return Max(.235f,Min(.965f,shape+rib+style.Lean*x-
                       StackCrack(angle,seed)-cut));
        }

        // seed identifies the stack. courses is its bedding interval count.
        // style supplies the main shoulder elevation. index selects its side.
        static List<Break> StackBreaks(int seed,int courses,StackStyle style,int index)
        {
            var result=new List<Break>(); // Local fracture events.
            int buttresses=6+(index%3); // Major rock buttress count.
            for(int b=0;b<buttresses;b++) // b is a buttress.
            {
                int id=seed+211*b; // Buttress seed.
                float angle=Turn*(b+.19f+.54f*H(id,101))/buttresses; // Bearing, radians.
                int count=3+(int)(5*H(id,102)); // Short ledges on this buttress.
                float offset=H(id,103); // Independent course phase.
                for(int k=0;k<count;k++) // k is a local ledge.
                {
                    float u=(k+.19f+.62f*H(id,k+110))/count; // Nominal height fraction.
                    float phase=Frac(u+.23f*offset); // Independent fracture phase.
                    int course=1+(int)(phase*(courses-2)); // Selected bedding course.
                    result.Add(new Break{
                        Angle=angle+.14f*R(id,k+120),
                        Width=.19f+.28f*H(id,k+130),
                        Depth=1.03f+2.01f*H(id,k+140),
                        Tilt=.82f*R(id,k+150),
                        Course=MaxI(1,MinI(courses-2,course)),
                        Shoulder=false,
                        Overhang=H(id,k+160)>.56f
                    });
                }
            }

            int broad=1+(index%2); // Major shoulder count.
            for(int k=0;k<broad;k++) // k is a major shoulder.
            {
                float elevation=k==0?Min(.74f,Max(.32f,style.Shoulder)):
                                .34f+.27f*H(seed,170); // Shoulder height fraction.
                result.Add(new Break{
                    Angle=style.Bearing+.71f+index*1.927f+k*2.67f,
                    Width=.61f+.26f*H(seed,k+171),
                    Depth=3.1f+.84f*H(seed,k+174),
                    Tilt=.54f*R(seed,k+176),
                    Course=MaxI(2,MinI(courses-2,(int)(elevation*courses+.5f))),
                    Shoulder=true,Overhang=k==0
                });
            }
            return result;
        }

        // a,b are ordered circular boundaries, m. s is the surface key.
        // The two circles may have different sample counts.
        void JoinRings(V[] a,V[] b,string s)
        {
            int i=0,j=0; // Current lower and upper perimeter indices.
            int n=a.Length,m=b.Length; // Perimeter sample counts.
            while(i<n || j<m)
            {
                int ia=i%n,ib=j%m; // Wrapped current indices.
                float nextA=i<n?(float)(i+1)/n:2; // Next lower angular fraction.
                float nextB=j<m?(float)(j+1)/m:2; // Next upper angular fraction.
                if(nextA<=nextB)
                {
                    Tri(s,a[ia],a[(i+1)%n],b[ib],V.Zero);
                    i++;
                }
                else
                {
                    Tri(s,a[ia],b[(j+1)%m],b[ib],V.Zero);
                    j++;
                }
            }
        }

        // s is a mineral key. a,b,c are ordered rock corners, m.
        // origin is the stack centre, m. gradient is the common bedding slope.
        void StackTriangle(string s,V a,V b,V c,V origin,V gradient)
        {
            V n=Unit(V.Cross(b-a,c-a),Y); // Sharp geometric face normal.
            V tangent=Unit(V.Cross(Y,n),X); // Local horizontal texture axis.
            float scale=Scale(s); // Texture repeat width, m.

            // p is a rock position, m. Result follows the inclined beds.
            UV Map(V p)
            {
                if(Abs(n.Y)>.77f)return Project(p,Y,s);
                V local=p-origin; // Stack-local position, m.
                float u=V.Dot(local,tangent); // Along-face distance, m.
                float v=local.Y-V.Dot(Flat(local),gradient); // Bedding elevation, m.
                return new UV((u+.067f*Sin(v*.69f))/scale,v/scale);
            }
            T(s,a,b,c,V.Zero,Map(a),Map(b),Map(c));
        }

        // a,b are the lower corners, m. c,d are the nesting lip corners, m.
        // origin is the stack centre, m. gradient is its bedding slope.
        // phase is circumferential texture phase, repeats. seed selects trail length.
        void StackStain(V a,V b,V c,V d,V origin,V gradient,float phase,int seed)
        {
            float width=Max(.08f,(V.Distance(a,b)+V.Distance(c,d))*.5f); // Patch width, m.
            float depth=.66f+.25f*H(seed,1010); // Runoff texture depth, repeats.
            float left=.935f+.02f*R(seed,1011); // Left source coordinate, repeats.
            float right=.935f+.02f*R(seed+1,1011); // Right source coordinate, repeats.
            float u=phase+width/7.6f; // Right texture coordinate, repeats.
            UV ua=new UV(phase,Max(.015f,left-depth)); // Lower left, repeats.
            UV ub=new UV(u,Max(.015f,right-depth)); // Lower right, repeats.
            UV uc=new UV(u,right),ud=new UV(phase,left); // Nesting edge, repeats.
            T(Birds,a,b,c,V.Zero,ua,ub,uc);
            T(Birds,a,c,d,V.Zero,ua,uc,ud);
        }

        // s is the charted stack. index selects its morphology.
        void Needle(ChartedWater.Stack s,int index)
        {
            int start=triangles; // Triangle count before the stack.
            int seed=310000+index*1000; // Stack variation seed.
            StackStyle style=Styles[index%Styles.Length]; // Stack morphology.
            V[] rim=Rim(s); // Original chart waterline, m.
            int water=rim.Length; // Waterline sample count.
            float radius=s.Radius,tall=s.Tall; // Chart dimensions, m.
            V axis=Rad(style.Bearing),cross=V.Cross(Y,axis); // Local horizontal axes.
            int courses=MaxI(11,(int)Ceiling(tall/2.7f)); // Bedding course count.
            int flyers=6+(int)(5*H(seed,500)); // Flight group size.
            const int caps=4; // Inward summit intervals.
            const int seats=18; // Reserved perched bird count.

            StackApron(s,seed);
            int apron=triangles-start; // Apron triangle cost.
            int fixedCost=apron+4*water+32*flyers+24*seats; // Reserved triangle count.
            int n=MaxI(32,MinI(76,(StackLimit-fixedCost)/(4*courses+8))); // Wall ray count.
            int last=2*courses; // Crown section index.
            V[,] ring=new V[last+caps+1,n]; // Continuous rock surface, m.
            V[] low=new V[n]; // Dark apron upper boundary, m.
            float[,] crowns=new float[caps+1,n]; // Raw summit fractions.
            float[] topRadius=new float[n]; // Crown radii, m.
            float[,] steps=new float[courses+1,n]; // Local step depths, m.
            float[,] offsets=new float[courses+1,n]; // Local bedding offsets, m.
            bool[,] shoulders=new bool[courses+1,n]; // Major shoulder flags.
            bool[,] overhangs=new bool[courses+1,n]; // Undercut lip flags.
            bool[,] occupied=new bool[courses+1,n]; // Nesting shelf flags.
            List<Break> breaks=StackBreaks(seed,courses,style,index); // Local fracture events.
            float dip=(6.5f+11.8f*H(seed,990))*PI/180; // Common bedding dip, radians.
            V gradient=Rad(style.Bearing+1.16f+1.84f*H(seed,991))*Tan(dip); // Rise per m.
            float highest=SummitShape(0,0,style,seed); // Highest raw summit fraction.

            for(int i=0;i<n;i++) // i is a geological ray.
            {
                float angle=Turn*i/n; // Ray bearing, radians.
                V f=Rad(angle); // Radial unit vector.
                float x=V.Dot(f,axis),z=V.Dot(f,cross); // Local direction components.
                float r=CrownRadius(angle,style,seed,i); // Crown radius fraction.
                topRadius[i]=radius*r;
                for(int k=0;k<=caps;k++) // k is a summit ring.
                {
                    float u=1-(float)k/(caps+1); // Remaining radial fraction.
                    float h=SummitShape(x*r*u,z*r*u,style,seed); // Raw crown height.
                    if(k==0)h-=.041f*Ease(-.37f,.53f,
                               LandNoise(x*2.7f,z*2.7f,seed+93))+.018f*H(seed,i+320);
                    crowns[k,i]=h;
                    highest=Max(highest,h);
                }

                foreach(Break step in breaks) // step is a fracture shelf.
                {
                    float delta=Atan2(Sin(angle-step.Angle),Cos(angle-step.Angle)); // Offset, radians.
                    float influence=1-Ease(.36f,1,Abs(delta)/step.Width); // Local shelf weight.
                    float depth=step.Depth*influence; // Radial change, m.
                    int j=step.Course; // Bedding course index.
                    if(depth<=steps[j,i])continue;
                    steps[j,i]=depth;
                    offsets[j,i]=step.Tilt*delta*influence;
                    shoulders[j,i]=step.Shoulder && influence>.28f;
                    overhangs[j,i]=step.Overhang && influence>.31f;
                }
            }

            for(int i=0;i<n;i++) // i is a vertical geological profile.
            {
                float angle=Turn*i/n; // Ray bearing, radians.
                V f=Rad(angle); // Outward radial unit vector.
                float x=V.Dot(f,axis),z=V.Dot(f,cross); // Local direction components.
                float summit=tall*crowns[0,i]/highest; // Crown elevation, m.
                float top=topRadius[i]; // Crown radius, m.
                float cleft=StackCrack(angle,seed); // Persistent fracture fraction.
                float rib=LandNoise(x*2.28f,z*2.28f,seed+121); // Major buttress field.
                float root=radius*Max(.76f,Min(.997f,.922f+.081f*rib-.54f*cleft)); // Foot radius, m.
                float trunk=Min(radius*.985f,Max(.41f*radius,
                            top+radius*(.137f+.091f*rib))); // Principal buttress radius, m.
                float baseY=.72f+.29f*H(seed,i+390); // Wet foot elevation, m.
                float projection=V.Dot(f,gradient); // Bedding gradient along this ray.
                float bottomBed=baseY-projection*root; // Foot bedding intercept, m.
                float topBed=summit-projection*top; // Summit bedding intercept, m.
                float highestBed=.84f*tall; // Interior course reference height, m.
                float previous=root; // Previous carrying radius, m.
                float previousBed=bottomBed; // Previous bedding elevation, m.
                low[i]=s.Point+f*root+Y*baseY;
                ring[0,i]=low[i];

                for(int j=1;j<courses;j++) // j is an inclined geological course.
                {
                    float t=(float)j/courses; // Nominal course fraction.
                    float startFade=1-Ease(0,.33f,t); // Foot adjustment weight.
                    float endFade=Ease(.55f,1,t); // Crown adjustment weight.
                    float common=highestBed*t; // Common bed intercept, m.
                    float q=common+startFade*bottomBed+
                            endFade*(topBed-highestBed)+offsets[j,i]; // Local bed intercept, m.
                    float room=Max(.31f,(topBed-bottomBed)/courses); // Mean local spacing, m.
                    float maximum=topBed-(courses-j)*Min(.36f,room*.43f); // Remaining height limit, m.
                    q=Max(previousBed+.24f,Min(maximum,q));

                    float transition=Ease(.04f,.28f,t); // Foot transition weight.
                    float retreat=Ease(.31f+.12f*rib,.97f,t); // Crown retreat weight.
                    float main=Mix(Mix(root,trunk,transition),top,retreat); // Continuous mass radius, m.
                    float planes=LandNoise(x*4.2f+t*.75f,z*4.2f-t*1.22f,seed+995); // Block field.
                    float chips=.19f*R(seed+i*29,j+997); // Broken edge displacement, m.
                    float persistent=.49f*planes+.18f*LandNoise(x*9+t,z*9-t,seed+996); // Erosion, m.
                    float support=0; // Broad buttress reinforcement, m.
                    float loss=0; // Local upper retreat, m.

                    for(int k=1;k<courses;k++) // k is a nearby ledge.
                    {
                        float depth=steps[k,i]; // Local shelf depth, m.
                        if(depth<.15f)continue;
                        float below=Max(0,1-(k-j)/3.1f); // Lower support fraction.
                        float above=Max(0,1-(j-k)/2.7f); // Upper retreat fraction.
                        if(j<k)support=Max(support,.47f*depth*below);
                        if(j>k)loss=Max(loss,.48f*depth*above);
                    }

                    float bedding=.11f+.31f*H(seed,j+1000); // Original shallow bedding relief, m.
                    float depthHere=steps[j,i]; // Short ledge depth, m.
                    float ledge=Max(bedding,depthHere); // Actual shelf retreat, m.
                    float middle=main+persistent+chips+support-loss; // Mid-bed radius, m.
                    float nose=middle+.52f*ledge; // Outer ledge radius, m.
                    float back=middle-.48f*ledge; // Inner ledge radius, m.
                    float over=overhangs[j,i]?.68f:.29f; // Permitted outward growth, m.
                    float rise=Max(.25f,q-previousBed); // Available carrying height, m.
                    nose=Min(nose,previous+Min(1.03f,over+.18f*rise));
                    nose=Max(.235f*radius,Min(radius+1.18f,nose));
                    back=Max(.22f*radius,Min(nose-.055f,back));
                    if(depthHere>1.1f)
                        back=Max(.22f*radius,Min(back,nose-Min(3.94f,ledge)));

                    float lip=.043f+.09f*H(seed+i*31,j+1020); // Bed thickness, m.
                    float outerY=q+projection*nose; // Inclined outer lip elevation, m.
                    float innerY=q+projection*back+lip; // Inclined inner lip elevation, m.
                    float belowY=ring[2*j-2,i].Y; // Previous inner elevation, m.
                    float ceiling=summit-.12f*(courses-j); // Remaining crown clearance, m.
                    outerY=Min(ceiling,Max(belowY+.12f,outerY));
                    innerY=Min(ceiling+.05f,Max(outerY-.38f,innerY));
                    // This ledge sagged so far that the rock above cut through its lip.
                    if(index==6 && outerY>23.9f && outerY<25.4f)innerY=Max(innerY,outerY+.02f);
                    if((index==1 || index==3) && belowY<1.8f)
                    {
                        // Up to a swimmer's head, 1.8 m, no rock stands outside the wall that stops boats.
                        float edge=radius-.10f; // Outermost corner at 1.8 m, m. The slanted edges between corners reach a little farther.
                        nose=Min(nose,outerY<=1.8f?edge:previous+(edge-previous)*(outerY-belowY)/(1.8f-belowY));
                        back=Min(back,nose-.055f);
                    }
                    ring[2*j-1,i]=s.Point+f*nose+Y*outerY;
                    ring[2*j,i]=s.Point+f*back+Y*innerY;
                    previous=back;
                    previousBed=q+lip;
                }

                ring[last-1,i]=s.Point+f*top+
                    Y*(summit-Min(.29f,.009f*tall));
                ring[last,i]=s.Point+f*top+Y*summit;

                for(int j=last-2;j>=1;j--) // j is a supporting section.
                {
                    if((j&1)==1)continue;
                    float above=Flat(ring[j+1,i]-s.Point).Length(); // Supported radius, m.
                    float here=Flat(ring[j,i]-s.Point).Length(); // Current radius, m.
                    float minimum=above-1.04f; // Minimum carrying radius, m.
                    if(here<minimum)
                    {
                        float y=ring[j,i].Y; // Current elevation, m.
                        ring[j,i]=s.Point+f*minimum+Y*y;
                        if(j>0)
                        {
                            float outer=Flat(ring[j-1,i]-s.Point).Length(); // Lower lip radius, m.
                            if(outer<minimum+.07f)
                                ring[j-1,i]=s.Point+f*(minimum+.07f)+Y*ring[j-1,i].Y;
                        }
                    }
                }

                for(int j=1;j<=caps;j++) // j is an inward summit ring.
                {
                    float u=1-(float)j/(caps+1); // Remaining radial fraction.
                    ring[last+j,i]=s.Point+f*(top*u)+Y*(tall*crowns[j,i]/highest);
                }
            }

            if(index==3 || index==7)BreakNeedleBeds(ring,steps,courses,n,seed);

            // Under water the stack draws in unevenly. Straight sides showed through the clear water as a column.
            V foot=s.Point+Y*Bed; // Submerged centre, m.
            V[] sunk=rim; // Lowest ring so far, m.
            foreach(var (deep,inward) in new[]{(3f,.13f),(9f,.4f),(-Bed,.88f)}) // deep: metres down. inward: radius share lost there.
            {
                V[] under=new V[water/4]; // Submerged ring, m.
                for(int i=0;i<under.Length;i++) // i is a submerged ray.
                {
                    V f=Rad(Turn*i/under.Length); // Outward radial unit vector.
                    float rough=.8f*LandNoise(f.X*2.3f+20,f.Z*2.3f+20,seed+771)+
                                .35f*LandNoise(f.X*5.1f+20,f.Z*5.1f+20,seed+773); // Unevenness, -1.15 to 1.15.
                    float cut=inward*Max(.1f,1+rough*(1-inward)); // Radius share lost on this ray.
                    under[i]=s.Point+f*(radius*(1-cut))-Y*deep;
                }
                JoinRings(under,sunk,Tide);
                sunk=under;
            }
            for(int i=0;i<sunk.Length;i++) // i is an edge of the lowest ring.
                Tri(Tide,foot,sunk[(i+1)%sunk.Length],sunk[i],-Y);
            JoinRings(rim,low,Tide);

            for(int j=1;j<courses;j++) // j is a nesting course.
            for(int i=0;i<n;i++) // i is a local ledge segment.
            {
                int k=(i+1)%n; // Next perimeter ray.
                V a=ring[2*j-1,i],b=ring[2*j-1,k]; // Outer edge, m.
                V c=ring[2*j,k],d=ring[2*j,i]; // Inner edge, m.
                float left=Flat(a-s.Point).Length()-Flat(d-s.Point).Length(); // Left depth, m.
                float right=Flat(b-s.Point).Length()-Flat(c-s.Point).Length(); // Right depth, m.
                float h=(a.Y+b.Y)*.5f/tall; // Relative nesting elevation.
                bool wide=Min(left,right)>.31f && (left+right)>.96f; // Supported shelf flag.
                float chance=h>.66f?.94f:h>.32f?.82f:.19f; // Colony probability.
                bool grass=shoulders[j,i] && shoulders[j,k]; // Broad shoulder flag.
                occupied[j,i]=wide && H(seed+i/2,j+1040)<chance &&
                               (!grass || H(seed+i,j+1060)>.56f);
            }

            int perched=0; // Birds placed on this stack.
            for(int j=last-1;j>=0;j--) // j is a wall or ledge interval.
            for(int i=0;i<n;i++) // i is a circumferential segment.
            {
                int k=(i+1)%n; // Wrapped next ray.
                V a=ring[j,i],b=ring[j,k]; // Lower edge, m.
                V c=ring[j+1,k],d=ring[j+1,i]; // Upper edge, m.
                V mid=(a+b+c+d)*.25f; // Face centre, m.
                V f=Rad(Turn*(i+.5f)/n); // Radial direction.
                int course=(j+1)/2; // Geological course index.
                bool shelf=(j&1)==1 && j<last-1; // Bedding ledge flag.
                bool grass=shelf && shoulders[course,i] && shoulders[course,k]; // Major shoulder.
                bool nests=shelf && occupied[course,i]; // Nesting surface.
                bool wash=!shelf && j<last-2 && occupied[j/2+1,i]; // Runoff beneath a shelf.
                float layer=V.Dot(Flat(mid-s.Point),gradient); // Bedding correction, m.
                float field=Region(mid+X*((mid.Y-layer)*.27f),7.6f,seed+452); // Mineral field.
                float cleft=StackCrack(Turn*(i+.5f)/n,seed); // Cleft fraction.
                string mat=mid.Y<1.62f?Tide:cleft>.151f?Joint:
                           field>.38f?Ash:field<-.62f?Breccia:Rock; // Wall material.

                if(shelf)
                {
                    float width=Flat(a-s.Point).Length()-Flat(d-s.Point).Length(); // Shelf depth, m.
                    if(grass)mat=field>.33f?Lip:Grass;
                    else if(nests)mat=Chalk;
                    else if(width>.66f && field>.03f)mat=Moss;
                    else if(width>.38f && field<-.12f)mat=Ash;
                }

                if(wash)
                {
                    float phase=Turn*i*radius/7.6f+.113f*course; // Stain phase, repeats.
                    StackStain(a,b,c,d,s.Point,gradient,phase,seed+i+course*71);
                }
                else
                {
                    StackTriangle(mat,a,b,c,s.Point,gradient);
                    StackTriangle(mat,a,c,d,s.Point,gradient);
                }

                if(nests && perched<seats && H(seed+i*17,j+472)>.46f)
                {
                    V normal=Unit(V.Cross(b-a,c-a),Y); // Actual nesting normal.
                    float depth=V.Distance(Flat(a),Flat(d)); // Shelf width, m.
                    if(normal.Y>.55f && depth>.48f && V.Distance(a,b)>.44f)
                    {
                        V seat=a*.34f+b*.32f+c*.34f; // Contact on shelf, m.
                        V heading=Unit(f+V.Cross(Y,f)*(.7f*R(seed+i,j+473)),f); // Heading.
                        if(seat.Y<tall-.55f)
                        {
                            Gannet(seat+Y*.025f,heading,seed+i*41+j,false);
                            perched++;
                        }
                    }
                }
            }

            V centre=s.Point+Y*(tall*SummitShape(0,0,style,seed)/highest); // Summit centre, m.
            for(int i=0;i<n;i++) // i is a summit sector.
            {
                int k=(i+1)%n; // Next ray.
                for(int j=0;j<caps;j++) // j is a cap interval.
                {
                    V a=ring[last+j,i],b=ring[last+j,k]; // Outer edge, m.
                    V c=ring[last+j+1,k],d=ring[last+j+1,i]; // Inner edge, m.
                    V mid=(a+b+c+d)*.25f; // Cap centre, m.
                    float green=Region(mid,4.8f,seed+491); // Grass field.
                    float slope=Unit(V.Cross(b-a,d-a),Y).Y; // Upward component.
                    string mat=style.GreenTop && slope>.52f && green>-.36f?
                               green>.32f?Lip:Grass:
                               green>.46f?Moss:green<-.53f?Rock:Ash; // Summit material.
                    Tri(mat,a,b,c,Y);
                    Tri(mat,a,c,d,Y);
                }
                Tri(style.GreenTop?Grass:Ash,centre,ring[last+caps,i],
                    ring[last+caps,k],Y);
            }

            for(int i=0;i<flyers;i++) // i is an airborne bird.
            {
                float a=Turn*(i+.32f+.39f*H(seed,i+501))/flyers; // Bearing, radians.
                V f=Rad(a),t=V.Cross(Y,f); // Radial and tangential axes.
                float range=radius+1.19f+.62f*H(seed,i+521); // Flight radius, m.
                float h=tall*(.38f+.57f*H(seed,i+541)); // Flight elevation, m.
                V p=s.Point+f*range+Y*h; // Bird centre, m.
                V heading=Unit(t*(H(seed,i+561)>.5f?1:-1)+
                               f*(.29f*R(seed,i+581)),t); // Flight direction.
                Gannet(p,heading,seed+i*53,true);
            }
        }

        // p is a pile axis, m. r is radius, m. tall is extra height, m.
        void TimberPile(V p,float r,float tall=0)
        {
            Drum(Pile,p+Y*Bed,r*1.07f,r,-Bed+.11f,9,false);
            Drum(Wood,p+Y*.09f,r,r*.98f,.36f+tall,9,false);
        }

        // p is a bollard foot, m.
        void Bollard(V p)
        {
            Box(Steel,p+Y*.055f,.68f,.11f,.57f);
            Drum(Steel,p+Y*.1f,.19f,.16f,.43f,10);
            Drum(Steel,p+Y*.53f,.245f,.245f,.085f,10);
        }

        // The chart controls the quay outline and finished deck elevation.
        void Quay()
        {
            V[] outline=NeedleSound.Pier; // Charted quay corners, m.
            V a=outline[0]+Y*Deck,b=outline[1]+Y*Deck; // South deck corners, m.
            V c=outline[2]+Y*Deck,d=outline[3]+Y*Deck; // North deck corners, m.
            Q(Wood,a,b,c,d,Y);
            Q(Pile,a-Y*.16f,d-Y*.16f,c-Y*.16f,b-Y*.16f,-Y);

            for(int i=0;i<4;i++) // i is a deck edge.
            {
                V l=outline[i]+Y*Deck,r=outline[(i+1)%4]+Y*Deck; // Edge endpoints, m.
                V f=Flat((l+r)*.5f-P(171.84f,300)); // Outward direction.
                float length=V.Distance(l,r); // Edge length, m.
                Sheet(Wood,l-Y*.16f,r-Y*.16f,r,l,f,0,length/2.88f,0,.16f/2.88f);
            }

            Box(Tide,P(171.84f,300)+Y*((Bed+.18f)*.5f),80.7f,.18f-Bed,30.9f);
            Box(Pile,P(171.84f,300)+Y*.30f,80.86f,.27f,31.1f);
            for(int side=0;side<2;side++) // side selects a long pier edge.
            {
                float n=side==0?283.48f:316.52f; // Pile northing, m.
                float sign=side==0?-1:1; // Outward northing sign.
                Box(Pile,P(171.84f,n)+Y*.29f,83.1f,.29f,.34f);
                for(int i=0;i<18;i++) // i is a longitudinal pile.
                {
                    float e=130.65f+i*(82.4f/17); // Pile easting, m.
                    V p=P(e,n); // Pile axis, m.
                    TimberPile(p,.25f+.038f*H(i,side+55),
                               i%2==0?1.1f+.5f*H(i,side+57):0);
                    if(i<17 && (i&1)==0)
                    {
                        V q=P(e+82.4f/17,n); // Next pile axis, m.
                        Beam(Pile,p-Y*1.55f,q+Y*.19f,.22f,.2f);
                    }
                    if(i%3==1)
                    {
                        Box(Wood,p+Z*(sign*.28f)-Y*.09f,.35f,2.07f,.19f);
                        Box(Steel,p+Z*(sign*.379f)+Y*.31f,.18f,.085f,.023f);
                        Box(Steel,p+Z*(sign*.28f)+Y*.934f,.37f,.064f,.21f);
                    }
                }
            }
            for(int i=0;i<8;i++) // i is an east-face pile.
            {
                float n=283.65f+i*32.7f/7; // Pile northing, m.
                V p=P(213.02f,n); // Pile axis, m.
                TimberPile(p,.31f);
                Box(Wood,p+X*.36f-Y*.075f,.22f,2.15f,.47f);
                Box(Steel,p+X*.478f+Y*.32f,.028f,.105f,.31f);
                Box(Steel,p+X*.36f+Y*1.013f,.26f,.067f,.51f);
                if(i<7)
                {
                    V q=P(213.02f,n+32.7f/7); // Next pile axis, m.
                    Beam(Pile,p-Y*1.2f,q+Y*.14f,.19f,.2f);
                }
            }
            Box(Pile,P(213.11f,300)+Y*.255f,.47f,.32f,33.6f);

            for(int i=0;i<8;i++) // i is an interior pile.
                TimberPile(P(149+(i%4)*16.5f,291+(i/4)*18),.25f);

            for(int i=0;i<5;i++) // i is an east-face fender.
            {
                float n=286.2f+i*6.88f; // Fender northing, m.
                V p=P(213.49f,n)-Y*.17f; // Fender centre, m.
                Ring(Rubber,p,Y,Z,.46f,.124f,16,6);
                Beam(Rope,p+Y*.41f-Z*.17f,P(213.23f,n-.23f)+Y*.47f,.047f,.047f);
                Beam(Rope,p+Y*.41f+Z*.17f,P(213.23f,n+.23f)+Y*.47f,.047f,.047f);
            }

            for(int i=0;i<5;i++) // i is an east-face bollard.
                Bollard(P(212.55f,284.6f+i*7.7f)+Y*Deck);
            for(int i=0;i<3;i++) // i is a south-face bollard.
                Bollard(P(160+i*21,283.95f)+Y*Deck);
            for(int i=0;i<4;i++) // i is a short edge timber.
            {
                float n=284.96f+9.64f*i; // Timber northing, m.
                Box(Wood,P(212.97f,n)+Y*.735f,.33f,.27f,2.32f);
            }
        }

        // o is an opening centre, m. u,f are tangent and outward unit axes.
        // w,h are opening dimensions, m. lit selects emissive glazing.
        void Window(V o,V u,V f,float w,float h,bool lit)
        {
            V p=o+f*.038f; // Glazing centre, m.
            Solid(lit?Lamp:Pane,p,u*(w*.5f),Y*(h*.5f),f*.042f);
            for(int j=0;j<2;j++) // j is a frame edge.
            {
                float sign=j==0?-1:1; // Edge sign.
                Solid(White,p+u*(sign*w*.5f)+f*.043f,u*.043f,Y*(h*.5f+.055f),f*.052f);
                Solid(White,p+Y*(sign*h*.5f)+f*.043f,u*(w*.5f+.05f),Y*.043f,f*.052f);
            }
            Solid(White,p+f*.069f,u*.023f,Y*(h*.5f),f*.028f);
            Solid(White,p+f*.1f,u*(w*.5f),Y*.023f,f*.028f);
            Solid(Steel,p-Y*(h*.5f+.092f)+f*.09f,u*(w*.5f+.14f),Y*.038f,f*.12f);
        }

        // p is a door foot, m. u,f are tangent and outward unit axes.
        // w,h are opening dimensions, m. sliding selects a warehouse door.
        void Door(V p,V u,V f,float w,float h,bool sliding)
        {
            V o=p+Y*(h*.5f)+f*.052f; // Door centre, m.
            Solid(sliding?Pile:Wood,o,u*(w*.5f),Y*(h*.5f),f*.065f);
            for(int j=0;j<2;j++) // j is a jamb.
            {
                float sign=j==0?-1:1; // Jamb direction sign.
                Solid(sliding?Wood:White,o+u*(sign*w*.5f)+f*.09f,
                      u*.064f,Y*(h*.5f+.09f),f*.075f);
            }
            Solid(Steel,o+Y*(h*.5f+.14f)+f*.11f,u*(w*.5f+.36f),Y*.08f,f*.11f);
            if(sliding)
            {
                Solid(Wood,o+f*.09f,u*.054f,Y*(h*.5f),f*.047f);
                for(int j=0;j<2;j++) // j is a diagonal brace.
                {
                    float sign=j==0?-1:1; // Brace direction sign.
                    Beam(Wood,o+f*.13f-Y*(h*.42f)+u*(sign*w*.04f),
                              o+f*.13f+Y*(h*.42f)+u*(sign*w*.45f),.115f,.072f);
                }
            }
            Solid(Steel,o+u*(w*.19f)-Y*(h*.17f)+f*.15f,u*.035f,Y*.19f,f*.046f);
        }

        // p is a mounting point, m. f is the outward unit direction.
        void WallLamp(V p,V f)
        {
            V o=p+f*.56f; // Shade centre, m.
            Beam(Steel,p+Y*.15f,o+Y*.15f,.068f,.068f);
            Drum(Steel,o,.34f,.09f,.21f,10);
            Drum(Lamp,o-Y*.28f,.178f,.21f,.28f,10);
            Drum(Steel,o-Y*.318f,.185f,.185f,.038f,8);
            Lamps.Add((o-Y*.35f,f));
        }

        // o is the floor centre, m. axis is the unit ridge direction.
        // length,width,wall,rise are dimensions, m. seed selects sheet variation.
        // house selects residential details. roofing is the roof material key.
        void Building(V o,V axis,float length,float width,float wall,float rise,
                      int seed,bool house,string roofing)
        {
            V u=V.Cross(Y,axis); // Cross-ridge unit axis.
            float x=width*.5f,z=length*.5f; // Half spans, m.
            float over=house?.27f:.39f; // Eave projection, m.
            float roofWidth=x+over,roofLength=z+over; // Roof half spans, m.
            float pitch=rise/x; // Roof gradient, m/m.
            float edgeHeight=wall-over*pitch; // Eave elevation, m.
            float ridge=wall+rise; // Ridge elevation, m.
            string siding=house?White:seed==600?Old:Red; // Siding key.
            string trim=house?White:Wood; // Exterior trim key.

            Solid(house?Ash:Pile,o+Y*.055f,u*x,Y*.065f,axis*z);
            for(int j=0;j<2;j++) // j selects a long wall.
            {
                float sign=j==0?-1:1; // Side sign.
                V f=u*sign; // Outward unit normal.
                V centre=o+f*x; // Wall foot, m.
                float phase=H(seed,j+91); // Siding phase, repeats.
                int panels=house?1:MaxI(3,(int)Ceiling(length/2.45f)); // Siding groups.

                for(int i=0;i<panels;i++) // i is a siding group.
                {
                    float a=-z+length*i/panels,b=-z+length*(i+1)/panels; // Panel ends, m.
                    string mat=house?White:H(seed+j*70,i+171)>.64f?Old:siding; // Paint key.
                    float k=Scale(mat); // Siding tile width, m.
                    Sheet(mat,centre+axis*a,centre+axis*b,centre+axis*b+Y*wall,
                          centre+axis*a+Y*wall,f,phase+a/k,phase+b/k,0,wall/k);
                }
                Solid(house?Ash:Pile,centre+Y*.18f+f*.035f,axis*z,Y*.18f,f*.055f);
                Solid(trim,centre+Y*(wall-.09f)+f*.055f,axis*z,Y*.088f,f*.068f);

                int bays=house?3:length>18?4:3; // Window bay count.
                int floors=house && wall>4.6f?2:1; // Occupied storey count.
                for(int floor=0;floor<floors;floor++) // floor is a storey index.
                for(int i=0;i<bays;i++) // i is a window bay.
                {
                    float at=length*((i+.5f)/bays-.5f); // Ridge coordinate, m.
                    float h=house?1.55f+floor*2.47f:wall*.54f; // Window height, m.
                    bool entrance=f.X>.5f && i==1 && floor==0; // Main door flag.
                    if(entrance)
                    {
                        Door(centre+axis*at,axis,f,house?1.04f:2.75f,house?2.15f:3.1f,!house);
                        if(!house)WallLamp(centre+axis*at+Y*3.48f+axis*1.75f,f);
                    }
                    else
                    {
                        bool lit=H(seed+floor*47,i+j*20)>(house?.82f:.71f); // Lit glazing flag.
                        Window(centre+axis*at+Y*h,axis,f,house?1.02f:1.38f,
                               house?1.27f:1.5f,lit);
                    }
                }

                V low=o+f*roofWidth+Y*edgeHeight; // Eave centre, m.
                V high=o+Y*ridge; // Ridge centre, m.
                V normal=Unit(Y+f*pitch,Y); // Roof normal.
                V slope=(high-low)*.5f; // Half-slope vector, m.
                V middle=(low+high)*.5f; // Roof panel centre, m.
                int sheets=house?1:MaxI(4,(int)Ceiling(length/2.3f)); // Sheet groups.
                for(int i=0;i<sheets;i++) // i is a roofing group.
                {
                    float at=-roofLength+(i+.5f)*2*roofLength/sheets; // Ridge coordinate, m.
                    float half=roofLength/sheets; // Sheet half-width, m.
                    string mat=!house && H(seed+j*51,i+201)>.73f?Old:roofing; // Sheet finish.
                    Solid(mat,middle+axis*at-normal*.052f,axis*half,slope,normal*.057f);
                    if(!house && i>0)
                    {
                        V shift=axis*(at-half)+normal*.024f; // Lap offset, m.
                        Beam(Steel,low+shift,high+shift,.042f,.036f);
                    }
                }
                Beam(Steel,low-axis*roofLength,low+axis*roofLength,.15f,.16f);
                V pipe=centre+axis*(z-.28f)+f*.21f; // Downpipe foot, m.
                Drum(Steel,pipe+Y*.1f,.07f,.07f,wall-.16f,7);

                if(!house)
                {
                    for(int i=0;i<3;i++) // i is a repaired siding panel.
                    {
                        float at=length*(H(seed+j*101,i+251)-.5f)*.87f; // Repair position, m.
                        float h=.31f+.44f*H(seed+j*43,i+254); // Repair height, m.
                        Solid(i==1?Old:Roof,centre+axis*at+Y*(.39f+h*.5f)+f*.022f,
                              axis*(.34f+.41f*H(seed,i+257)),Y*(h*.5f),f*.027f);
                    }
                }
            }

            for(int j=0;j<2;j++) // j selects a gable.
            {
                float sign=j==0?-1:1; // Gable direction sign.
                V f=axis*sign; // Gable outward normal.
                V centre=o+f*z; // Wall foot, m.
                V left=centre-u*x+Y*wall,right=centre+u*x+Y*wall; // Top corners, m.
                V apex=centre+Y*ridge; // Gable apex, m.
                float k=Scale(siding); // Siding tile width, m.
                Sheet(siding,centre-u*x,centre+u*x,right,left,f,0,width/k,0,wall/k);
                T(siding,left,right,apex,f,new UV(0,wall/k),new UV(width/k,wall/k),
                  new UV(x/k,ridge/k));

                for(int side=0;side<2;side++) // side selects a corner post.
                {
                    float direction=side==0?-1:1; // Corner sign.
                    V corner=centre+u*(x*direction); // Corner foot, m.
                    Solid(trim,corner+Y*(wall*.5f),u*.082f,Y*(wall*.5f),f*.09f);
                    Beam(trim,corner+u*(over*direction)+Y*edgeHeight,
                         apex,.15f,.17f);
                }

                if(house)
                {
                    for(int i=0;i<2;i++) // i is a gable window column.
                    {
                        float at=(i==0?-.47f:.47f)*x; // Gable coordinate, m.
                        Window(centre+u*at+Y*1.55f,u,f,1.01f,1.25f,false);
                        if(wall>4.6f)Window(centre+u*at+Y*4.02f,u,f,.97f,1.17f,false);
                    }
                    if(rise>1.7f)Window(centre+Y*(wall+.61f),u,f,.72f,.73f,false);
                }
                else
                {
                    Door(centre-u*(x*.19f),u,f,3.1f,3.45f,true);
                    Window(centre+u*(x*.59f)+Y*1.56f,u,f,1.23f,1.47f,H(seed,j+40)>.64f);
                    Window(centre+Y*(wall+rise*.34f),u,f,1.02f,1.27f,false);
                    if(f.X>-.1f)WallLamp(centre-u*(x*.19f+1.95f)+Y*3.84f,f);
                }
            }

            Beam(Steel,o-axis*roofLength+Y*ridge,o+axis*roofLength+Y*ridge,.225f,.19f);
            V stack=o-axis*(length*.22f)+u*(width*.17f)+Y*(ridge-rise*.34f-.18f); // Flue foot, m.
            if(house)
            {
                Box(White,stack+Y*.84f,.52f,1.9f,.55f);
                Box(Steel,stack+Y*1.82f,.65f,.13f,.68f);
            }
            else
            {
                Drum(Steel,stack,.207f,.207f,2.46f,10);
                Drum(Steel,stack+Y*2.46f,.27f,.27f,.11f,10);
                Drum(Roof,stack,.36f,.23f,.46f,10);
            }
        }

        // Low service building preserving the lighthouse sightline.
        void Store()
        {
            V p=P(161.1f,297.55f)+Y*Deck; // Service building floor, m.
            float half=3.05f,depth=4.8f; // Half-width and half-depth, m.
            V front=p+X*depth,back=p-X*depth; // Wall feet, m.
            V top=front+Y*3.38f,high=back+Y*4.45f; // Roof edges, m.
            Sheet(Old,front-Z*half,front+Z*half,top+Z*half,top-Z*half,X,
                  0,2*half/Scale(Old),0,3.38f/Scale(Old));
            for(int i=0;i<2;i++) // i is a side wall.
            {
                V edge=Z*((i==0?-1:1)*half); // Wall offset, m.
                Q(Red,front+edge,back+edge,high+edge,top+edge,edge);
                Beam(Wood,front+edge,top+edge,.13f,.13f);
            }
            Q(Old,back-Z*half,back+Z*half,high+Z*half,high-Z*half,-X);
            Q(Pile,front-Z*half,front+Z*half,back+Z*half,back-Z*half,-Y);
            V slope=Unit(high-top,-X); // Roof slope direction.
            V normal=Unit(Y+X*(1.07f/9.6f),Y); // Upward roof normal.
            Solid(Roof,(top+high)*.5f-normal*.055f,Z*3.28f,
                  slope*(V.Distance(top,high)*.5f+.29f),normal*.065f);
            Beam(Steel,top-Z*3.28f,top+Z*3.28f,.17f,.17f);
            Door(front-Z*.8f,Z,X,1.78f,2.59f,false);
            Window(front+Z*1.56f+Y*1.96f,Z,X,1.13f,1.05f,true);
            WallLamp(front-Z*2.16f+Y*2.95f,X);
        }

        // e,n are chart coordinates, m. length,width,wall,rise are dimensions, m.
        // roof is a material key. seed is a house variation index.
        void House(float e,float n,float length,float width,float wall,float rise,
                   string roof,int seed)
        {
            V p=P(e,n); // House centre, m.
            float grade=HarbourGrade(p); // Ground elevation, m.
            float level=grade+.39f; // Finished floor elevation, m.
            for(int i=0;i<4;i++) // i is a foundation corner.
            {
                V corner=p+X*((i&1)==0?-width*.5f:width*.5f)
                          +Z*((i&2)==0?-length*.5f:length*.5f); // Corner, m.
                level=Max(level,HarbourGrade(corner)+.14f);
            }
            Box(Ash,p+Y*((level-1)*.5f),width+.16f,level+1,length+.16f);
            Building(p+Y*level,Z,length,width,wall,rise,seed,true,roof);
            for(int i=0;i<3;i++) // i is a front step.
            {
                float h=level-.16f*(i+1); // Step elevation, m.
                Box(Ash,p+X*(width*.5f+.19f+i*.32f)+Y*(h*.5f),.35f,h,1.62f);
            }
        }

        // p is a crate foot, m. w,d,h are dimensions, m. seed selects the finish.
        void Crate(V p,float w,float d,float h,int seed)
        {
            string mat=H(seed,1)>.55f?Gear:Wood; // Crate material.
            Box(mat,p+Y*(h*.5f),w,h,d);
            for(int i=0;i<2;i++) // i selects upper or lower cleats.
            {
                float y=i==0?.09f:h-.09f; // Cleat elevation, m.
                Box(Wood,p+Y*y+X*(w*.5f+.024f),.055f,.117f,d+.06f);
                Box(Wood,p+Y*y-Z*(d*.5f+.024f),w+.06f,.117f,.055f);
                Box(Wood,p+Y*y+Z*(d*.5f+.024f),w+.06f,.117f,.055f);
            }
            for(int i=0;i<2;i++) // i selects a front corner.
                Box(Wood,p+X*(w*.5f+.052f)+Z*((i==0?-1:1)*(d*.5f-.067f))+Y*h*.5f,
                    .063f,h,.11f);
            Box(Steel,p+X*(w*.5f+.036f)+Y*(h*.71f),.045f,.087f,.31f);
        }

        // p is a mast foot, m. f is the arm direction.
        void YardLight(V p,V f)
        {
            Drum(Steel,p,.135f,.083f,5.85f,10);
            Drum(Pile,p,.23f,.19f,.32f,10);
            V arm=p+Y*5.67f+f*1.08f; // Lantern suspension point, m.
            Beam(Steel,p+Y*5.67f,arm,.105f,.105f);
            Beam(Steel,p+Y*4.98f,arm-f*.21f,.062f,.062f);
            Drum(Steel,arm-Y*.23f,.41f,.13f,.23f,12);
            Drum(Lamp,arm-Y*.49f,.29f,.33f,.26f,12);
            Lamps.Add((arm-Y*.65f,V.Zero));
        }

        // p is a buoy foot, m. seed selects its scale.
        void Float(V p,int seed)
        {
            float radius=.23f+.075f*H(seed,7); // Maximum radius, m.
            Drum(Orange,p,.42f*radius,radius,.24f,10);
            Drum(Orange,p+Y*.24f,radius,radius*.94f,.19f,10);
            Drum(White,p+Y*.43f,radius*.94f,radius*.81f,.1f,10);
            Drum(Orange,p+Y*.53f,radius*.81f,radius*.27f,.18f,10);
            Drum(Steel,p+Y*.71f,.041f,.041f,.093f,7);
        }

        // Working quay, original sheds, shore houses and fishing equipment.
        void Works()
        {
            Quay();
            Building(P(179,290.2f)+Y*Deck,X,22.4f,11.3f,6.15f,3.62f,400,false,Roof);
            Building(P(183.2f,308.35f)+Y*Deck,Z,14.2f,12.6f,5.72f,3.08f,500,false,Roof);
            Building(P(156.4f,307.3f)+Y*Deck,X,15.8f,12.9f,4.8f,2.64f,600,false,Roof);
            Store();

            House(120.3f,280.6f,8.3f,6.8f,4.95f,2.12f,Tile,1101);
            House(121.6f,317.5f,8.1f,6.7f,4.82f,2.03f,Green,1102);
            House(132.3f,323.5f,7.2f,6.2f,3.12f,1.87f,Tile,1103);

            for(int i=0;i<12;i++) // i is a southern cargo position.
            {
                int row=i/4,col=i%4; // Cargo grid indices.
                V p=P(194.8f+col*1.68f,285.3f+row*1.54f)+Y*Deck; // Crate foot, m.
                float h=.84f+.32f*H(i,73); // Crate height, m.
                Crate(p,1.43f,1.28f,h,700+i);
                if(i==1 || i==5 || i==8 || i==9)
                    Crate(p+Y*h,1.34f,1.19f,.88f,800+i);
            }
            for(int i=0;i<5;i++) // i is a northern cargo position.
                Crate(P(193.8f+i*1.48f,314.4f)+Y*Deck,1.29f,1.24f,.87f,902+i);

            YardLight(P(205.1f,285.1f)+Y*Deck,-Z);
            YardLight(P(205.7f,314.4f)+Y*Deck,Z);
            YardLight(P(171.4f,298.1f)+Y*Deck,X);

            for(int i=0;i<4;i++) // i is a rope coil.
            {
                V p=P(208.6f,289.8f+i*6.5f)+Y*(Deck+.047f); // Coil centre, m.
                for(int j=0;j<2;j++) // j is a rope turn.
                    Ring(Rope,p,X,Z,.27f+j*.091f,.044f,12,4);
            }
            for(int i=0;i<6;i++) // i is a stored float.
                Float(P(195.3f+(i%3)*.69f,310.5f+(i/3)*.73f)+Y*Deck,970+i);
        }

        // Original lighthouse position, elevation and gallery.
        void Lighthouse()
        {
            V p=P(LightE,LightN); // Tower axis, m.
            V basePoint=p+Y*Plinth; // Tower footing, m.
            const int sides=32; // Tower revolution segment count.

            Drum(Rock,p+Y*2,6.26f,5.08f,Plinth-2.39f,sides);
            Drum(Steel,basePoint-Y*.39f,5.1f,5.1f,.39f,sides);
            Drum(White,basePoint,3.73f,3.56f,1.13f,sides);
            Drum(White,basePoint+Y*1.13f,3.56f,2.17f,16.28f,sides);
            Drum(Steel,basePoint+Y*17.41f,2.19f,2.24f,.29f,sides);
            Drum(White,basePoint+Y*17.7f,2.24f,2.81f,.67f,sides);
            Drum(Steel,basePoint+Y*18.37f,3.13f,3.13f,.32f,sides);
            Drum(White,basePoint+Y*18.69f,1.91f,1.91f,.68f,24);
            Drum(Steel,basePoint+Y*19.37f,2.02f,2.02f,.16f,24);

            for(int i=0;i<16;i++) // i is a gallery post.
            {
                V f=Rad(Turn*i/16); // Radial unit vector.
                V q=basePoint+f*2.96f+Y*18.68f; // Post foot, m.
                Drum(Steel,q,.043f,.041f,1.14f,6);
            }
            Ring(Steel,basePoint+Y*19.79f,X,Z,2.96f,.054f,32,5);
            Ring(Steel,basePoint+Y*19.25f,X,Z,2.96f,.033f,32,5);

            Drum(Lamp,basePoint+Y*19.53f,1.47f,1.47f,2.24f,24);
            for(int i=0;i<12;i++) // i is a lantern mullion.
            {
                V f=Rad(Turn*i/12); // Radial unit vector.
                V t=V.Cross(Y,f); // Tangential unit vector.
                V q=basePoint+f*1.67f+Y*20.65f; // Mullion centre, m.
                Solid(Steel,q,t*.055f,Y*1.18f,f*.075f);
            }

            Drum(Steel,basePoint+Y*21.77f,1.96f,1.96f,.17f,24);
            Drum(Steel,basePoint+Y*21.94f,2.12f,1.49f,.49f,24);
            Drum(Steel,basePoint+Y*22.43f,1.49f,.64f,.53f,24);
            Drum(Steel,basePoint+Y*22.96f,.64f,.24f,.18f,20);
            Drum(Steel,basePoint+Y*23.14f,.15f,.076f,1.19f,10);

            for(int i=0;i<3;i++) // i is a tower window.
            {
                float h=4.75f+i*4.23f; // Window elevation above footing, m.
                V f=Rad(PI*.5f+(i%2==0?.18f:-.32f)); // Window direction.
                V t=V.Cross(Y,f); // Window horizontal axis.
                float radius=3.56f-(h-1.13f)*1.39f/16.28f; // Tower radius, m.
                V q=basePoint+f*radius+Y*h; // Window centre, m.
                Solid(Steel,q,t*.32f,Y*.68f,f*.091f);
                Solid(Pane,q+f*.1f,t*.235f,Y*.575f,f*.025f);
                Solid(White,q-Y*.72f+f*.09f,t*.4f,Y*.065f,f*.155f);
            }
            Door(basePoint+X*3.62f,Z,X,1.31f,2.42f,false);

            for(int i=0;i<17;i++) // i is a foundation boulder.
            {
                V f=Rad(Turn*i/17); // Radial unit vector.
                V t=V.Cross(Y,f); // Tangential unit vector.
                V q=p+f*(5.4f+2.8f*H(i,101))+Y*(Plinth-2.19f+.48f*R(i,102)); // Centre, m.
                Boulder(q,t,f,1.47f+.64f*H(i,103),1.57f,1.87f,49000+i,Ash);
            }
        }

        // Build continuous terrain and fixed structures before allocating detail.
        void Build()
        {
            List<Station> line=Stations(CoastPath(),false,71); // Mainland profiles.
            Coast(line,0);
            Coast(Returns(0),1);
            Coast(Returns(1),2);

            V[] shore=NeedleSound.Map.Land[2]; // Island shore, m.
            V[] loop=new V[shore.Length+1]; // Island loop with land on the right, m.
            for(int i=0;i<loop.Length;i++) // i is an island vertex.
                loop[i]=shore[(shore.Length-i)%shore.Length];
            Coast(Stations(loop,true,8071),3);
            Deposits();
            for(int i=0;i<vaults.Count;i++)Excavate(vaults[i]); // i is a sea cave.
            for(int i=0;i<benches.Count;i++)Causeway(benches[i]); // i is a causeway.

            ChartedWater.Stack[] stacks=NeedleSound.Map.Stacks; // Charted needles.
            for(int i=0;i<stacks.Length;i++) // i is a charted needle.
                Needle(stacks[i],i);

            Lighthouse();
            Works();
            Columns();
        }

        public NeedleArt()
        {
            Build();
            fronts.Clear();
            rubble.Clear();
            vaults.Clear();
            benches.Clear();
            runs.Clear();
            open.Clear();
        }

        // Colour is sRGB. Normal and Mask contain linear channels.
        public sealed class Maps
        {
            public const int Size=1024; // Texture side length, pixels.
            public readonly byte[] Colour=new byte[Size*Size*4]; // Albedo RGBA, bytes.
            public readonly byte[] Normal=new byte[Size*Size*4]; // Tangent normal RGBA, bytes.
            public readonly byte[] Mask=new byte[Size*Size*4]; // Metal, AO, unused, smoothness, bytes.

            // x is a normalised channel.
            static byte Byte(float x)=>(byte)(Sat(x)*255+.5f);

            // u,v are texture repeats. nx,ny are lattice periods per tile.
            static float Noise(float u,float v,int nx,int ny)
            {
                float x=Frac(u)*nx,y=Frac(v)*ny; // Lattice coordinates, cells.
                int i=(int)x,j=(int)y; // Lower lattice indices.
                int k=(i+1)%nx,l=(j+1)%ny; // Wrapped neighbour indices.
                i%=nx;j%=ny;
                x=Frac(x);y=Frac(y);
                x=x*x*x*(x*(x*6-15)+10);
                y=y*y*y*(y*(y*6-15)+10);
                return Mix(Mix(H(i,j),H(k,j),x),Mix(H(i,l),H(k,l),x),y);
            }

            // x is a periodic phase, cycles.
            static float Seam(float x)=>Abs(Frac(x+.5f)-.5f);

            // r,g,b are sRGB byte values.
            static V RGB(float r,float g,float b)=>new V(r,g,b)/255;

            // Shared periodic microstructure for the material set.
            static class Fields
            {
                internal static readonly float[] Fine=new float[Size*Size]; // Fine chips, fraction.
                internal static readonly float[] Grit=new float[Size*Size]; // Grain, fraction.
                internal static readonly float[] Rain=new float[Size*Size]; // Runoff, fraction.
                internal static readonly float[] Bed=new float[Size*Size]; // Bedding detail, fraction.
                internal static readonly float[] Blade=new float[Size*Size]; // Grass fibres, fraction.
                internal static readonly float[] Wear=new float[Size*Size]; // Weathering, fraction.
                internal static readonly float[] Patch=new float[Size*Size]; // Equipment patches, fraction.
                internal static readonly float[] Run=new float[Size*Size]; // Guano trails, fraction.
                internal static readonly float[] Fleck=new float[Size*Size]; // Fine inclusions, fraction.
                internal static readonly float[] Stone=new float[Size*Size]; // Metre-scale stone, fraction.
                internal static readonly float[] Chip=new float[Size*Size]; // Broken chips, fraction.
                internal static readonly float[] Crack=new float[Size*Size]; // Transverse cracks, fraction.
                internal static readonly float[] Split=new float[Size*Size]; // Oblique seams, fraction.
                internal static readonly float[] Lichen=new float[Size*Size]; // Lichen patches, fraction.
                internal static readonly float[] Tufts=new float[Size*Size]; // Turf cushions, fraction.
                internal static readonly float[] Oxide=new float[Size*Size]; // Mineral stains, fraction.
                internal static readonly float[] Clast=new float[Size*Size]; // Signed ash clast tint.
                internal static readonly float[] Relief=new float[Size*Size]; // Clast relief, m.
                internal static readonly float[] Pit=new float[Size*Size]; // Vesicle coverage.
                internal static readonly float[] Lamina=new float[Size*Size]; // Fine level bed tint.
                internal static readonly float[] Parting=new float[Size*Size]; // Soft bed parting coverage.
                internal static readonly float[] Rich=new float[Size*Size]; // Clast-bearing bed coverage.

                // count is inclusion count. min,max are radii, pixels.
                // seed selects a population. pits selects eroded cavities.
                static void Scatter(int count,float min,float max,int seed,bool pits)
                {
                    for(int k=0;k<count;k++) // k is an inclusion.
                    {
                        int id=seed+k*17; // Inclusion variation index.
                        float x=Size*H(id,1),y=Size*H(id,2); // Centre, pixels.
                        int centre=(int)y*Size+(int)x; // Centre texel index.
                        float density=Rich[centre]; // Local clast-bearing bed strength.
                        float chance=pits?.46f+.41f*density:
                                     min>2.8f?.014f+.93f*density*density:
                                     .025f+.965f*density; // Local inclusion probability.
                        if(H(id,19)>chance)continue;
                        float r=Mix(min,max,H(id,3)*H(id,3)); // Major radius, pixels.
                        float b=r*(.54f+.41f*H(id,4)); // Minor radius, pixels.
                        float angle=Turn*H(id,5); // Inclusion bearing, radians.
                        float ca=Cos(angle),sa=Sin(angle); // Rotation coefficients.
                        float colour=R(id,6)>.06f?.19f+.29f*H(id,7):
                                     -.18f-.27f*H(id,8); // Signed mineral tint.
                        float lift=(.00074f+.00069f*r)*(.6f+.4f*H(id,9)); // Relief, m.
                        float clip=.67f+.23f*H(id,10); // Angular corner cut fraction.
                        int extent=(int)Ceiling(r+1); // Bounding half-width, pixels.
                        for(int j=(int)y-extent;j<=(int)y+extent;j++) // j is a candidate row.
                        for(int i=(int)x-extent;i<=(int)x+extent;i++) // i is a candidate column.
                        {
                            float dx=i+.5f-x,dy=j+.5f-y; // Centre offsets, pixels.
                            float u=(dx*ca+dy*sa)/r; // Relative major coordinate.
                            float v=(dy*ca-dx*sa)/b; // Relative minor coordinate.
                            float shape=Max(Max(Abs(u),Abs(v)),
                                        Max(Abs(.79f*u+.65f*v)/clip,
                                            Abs(.58f*u-.81f*v)/.94f)); // Polygon distance.
                            if(shape>1.24f)continue;
                            int at=((j+Size)%Size)*Size+(i+Size)%Size; // Wrapped texel.
                            float aa=Min(.57f,.39f/Max(.5f,r)); // Antialias half-width fraction.
                            float cover=1-Ease(1-aa,1+aa,shape); // Antialiased coverage.
                            if(pits)
                            {
                                Pit[at]=Max(Pit[at],cover);
                                Relief[at]-=.0033f*cover;
                            }
                            else
                            {
                                Clast[at]=Mix(Clast[at],colour,cover);
                                Relief[at]=Mix(Relief[at],lift*(1-.24f*shape),cover);
                            }
                        }
                    }
                }

                static Fields()
                {
                    for(int j=0;j<Size;j++) // j is a texture row, pixels.
                    for(int i=0;i<Size;i++) // i is a texture column, pixels.
                    {
                        int q=j*Size+i; // Pixel index.
                        float u=(i+.5f)/Size,v=(j+.5f)/Size; // Texel centre, repeats.
                        float w=Noise(u+.19f,v+.37f,11,13); // Local warp, fraction.
                        float z=Noise(u+.37f,v+.18f,27,23); // Independent warp, fraction.
                        float a=u+.029f*(w-.5f)+.009f*(z-.5f); // Warped U, repeats.
                        float b=v+.027f*(z-.5f)+.013f*(w-.5f); // Warped V, repeats.
                        float fine=Noise(a,b,127,119); // Fine stone structure.
                        float grit=H(i+910,j+477); // Independent grain.
                        float wear=Noise(a+.03f,b+.12f,23,31); // Medium weathering.
                        float body=Noise(a+.27f,b+.11f,9,11); // Largest stone feature.
                        float flake=Noise(a+.009f*z,b+.013f*w,53,67); // Decimetre chips.
                        float bed=Noise(u+.006f*z,b,31,137); // Narrow bedding.
                        float rain=Noise(u+.004f*w+.002f*fine,v,139,17); // Mineral runs.
                        float fleck=Noise(a,b,231,197); // Small inclusions.
                        float band=Seam(13*v+.41f*w+.19f*z+.047f*fine+
                                         .026f*flake); // Joint distance, cycles.
                        float oblique=Seam(9*u+3*v+.51f*z+.31f*wear+
                                           .055f*fine); // Split distance, cycles.
                        float broken=Ease(.29f,.65f,.57f*wear+.43f*flake); // Joint persistence.
                        float seam=(1-Ease(.008f,.045f,band))*broken; // Open joint coverage.
                        float fracture=(1-Ease(.004f,.033f,oblique))*
                                       Ease(.38f,.68f,.61f*body+.39f*wear); // Mineral split.
                        float cushion=Noise(a+.014f*wear,b+.021f*body,17,21); // Turf cushions.
                        float colony=Noise(a+.015f*flake,b+.014f*wear,37,39); // Lichen centres.
                        float lichen=Ease(.594f,.765f,.48f*colony+.24f*cushion+
                                          .17f*fine+.11f*grit); // Lichen coverage.
                        float oxide=Ease(.57f,.76f,.43f*rain+.31f*wear+
                                         .26f*flake); // Mineral stain coverage.
                        Fine[q]=fine;
                        Grit[q]=grit;
                        Rain[q]=rain;
                        Bed[q]=bed;
                        Blade[q]=Noise(a+.003f*z,b,337,109);
                        Wear[q]=wear;
                        Patch[q]=Noise(u+.03f*z,v+.03f*w,7,9);
                        Run[q]=.58f*Noise(u+.0028f*w,v,157,5)
                              +.42f*Noise(u+.007f*z,v,51,9);
                        Fleck[q]=fleck;
                        Stone[q]=body;
                        Chip[q]=flake;
                        Crack[q]=seam;
                        Split[q]=fracture;
                        Lichen[q]=lichen;
                        Tufts[q]=cushion;
                        Oxide[q]=oxide;

                        float level=v+.00165f*(w-.5f)+
                                    .00073f*(wear-.5f)+.00031f*(fine-.5f); // Ash bed height, repeats.
                        float coarse=Noise(u+.27f,level+.19f,4,79); // Broad laminae.
                        float middle=Noise(u+.13f,level+.41f,9,151); // Mid-sized laminae.
                        float thin=Noise(u+.41f,level+.27f,17,293); // Fine laminae.
                        float layer=.45f*coarse+.36f*middle+.19f*thin; // Combined lamina tint.
                        float packet=.73f*Noise(u+.17f,level+.31f,5,23)+
                                     .27f*Noise(u+.39f,level+.12f,11,47); // Clast packet field.
                        float rich=Ease(.39f,.65f,packet+.11f*(coarse-.5f)); // Rich bed coverage.
                        float part=Ease(.57f,.82f,.61f*middle+
                                   .23f*thin+.16f*wear); // Recessed parting coverage.
                        Lamina[q]=layer;
                        Parting[q]=part;
                        Rich[q]=rich;
                    }
                    Scatter(790,.0f+2.91f,6.85f,170001,false);
                    Scatter(31900,.59f,2.81f,310003,false);
                    Scatter(22600,.49f,1.48f,510007,true);
                }
            }

            // surface is a registered non-emissive material key.
            public Maps(string surface)
            {
                bool known=false; // Registered material flag.
                foreach(string name in Surfaces) // name is a registered material key.
                    if(name==surface)known=true;
                if(!known)throw new ArgumentException("Unknown Needle Sound material.",nameof(surface));

                const int n=Size; // Texture resolution, pixels.
                float[] relief=new float[n*n]; // Surface displacement, m.
                float scale=Scale(surface); // Physical repeat width, m.
                V baseColour=RGB(70,75,80); // Default basalt albedo. Dry rock reflects 5 to 12% of the light: darker paint goes black in the game's shade.
                int kind=0; // Surface family index.
                float roughness=1; // Relative displacement strength.
                float baseAO=1; // Undisturbed ambient occlusion fraction.
                bool shaft=surface==Rock || surface==Joint || surface==Birds; // Basalt flag.

                switch(surface)
                {
                    case Rock:baseColour=RGB(70,75,80);break;
                    case Joint:baseColour=RGB(50,55,60);baseAO=.79f;break;
                    case Ash:baseColour=RGB(86,86,79);roughness=1.34f;break;
                    case Brown:baseColour=RGB(107,94,71);kind=16;break;
                    case Rust:baseColour=RGB(109,92,69);kind=16;break;
                    case Breccia:baseColour=RGB(81,81,73);roughness=1.38f;break;
                    case Ochre:baseColour=RGB(112,99,74);kind=16;break;
                    case Ravine:baseColour=RGB(103,90,69);kind=16;baseAO=.98f;break;
                    case Tide:baseColour=RGB(40,48,48);kind=1;break;
                    case Salt:baseColour=RGB(128,128,119);kind=2;break;
                    case Moss:baseColour=RGB(61,73,39);kind=3;break;
                    case Grass:baseColour=RGB(60,83,34);kind=4;break;
                    case Lip:baseColour=RGB(87,93,46);kind=4;break;
                    case CaveRock:baseColour=RGB(20,22,24);kind=17;baseAO=.1f;break;
                    case Birds:baseColour=RGB(70,75,80);kind=5;break;
                    case Chalk:kind=6;break;
                    case Red:case Old:case Roof:case Green:case Tile:kind=7;break;
                    case Wood:case Pile:kind=8;break;
                    case White:kind=9;break;
                    case Steel:kind=10;break;
                    case Pane:kind=11;break;
                    case Rubber:kind=12;break;
                    case Gear:case Orange:kind=13;break;
                    case Rope:kind=14;break;
                    case Feather:baseColour=RGB(224,223,210);kind=15;break;
                    case Wing:baseColour=RGB(31,35,39);kind=15;break;
                }

                for(int j=0;j<n;j++) // j is a texture row, pixels.
                for(int i=0;i<n;i++) // i is a texture column, pixels.
                {
                    int q=j*n+i,k=q*4; // Pixel and byte indices.
                    float u=(i+.5f)/n,v=(j+.5f)/n; // Texel centre, repeats.
                    float fine=Fields.Fine[q],grit=Fields.Grit[q]; // Fine chips and grain.
                    float rain=Fields.Rain[q],bed=Fields.Bed[q]; // Runoff and bedding.
                    float blade=Fields.Blade[q],fleck=Fields.Fleck[q]; // Fibres and inclusions.
                    float wear=Fields.Wear[q],patch=Fields.Patch[q]; // Weathering fields.
                    float stone=Fields.Stone[q],chip=Fields.Chip[q]; // Rock detail.
                    float crack=Fields.Crack[q],split=Fields.Split[q]; // Fracture coverage.
                    float lichen=Fields.Lichen[q],tuft=Fields.Tufts[q]; // Organic cover.
                    float grain=.34f*fine+.26f*fleck+.24f*grit+.16f*bed; // Composite grain.
                    float metallic=0,ao=baseAO,smooth=.24f; // Physical mask fractions.
                    float height=0; // Surface displacement, m.
                    V colour=baseColour; // Albedo, normalised sRGB.

                    switch(kind)
                    {
                        case 0:
                        case 5:
                        {
                            float pits=Ease(.64f,.86f,.43f*chip+.32f*fine+.25f*fleck); // Vesicles.
                            float fissure=shaft?crack:Max(.64f*crack,split); // Principal fracture.
                            float fracture=shaft?split*.69f:split; // Secondary fracture.
                            float oxide=Fields.Oxide[q]; // Mineral runoff coverage.
                            float wash=Ease(.52f,.78f,.64f*rain+.36f*wear); // Wet stains.
                            float quartz=Ease(.76f,.93f,.47f*fleck+.32f*chip+.21f*grit); // Light grains.
                            float value=1.04f+.28f*(stone-.5f)+.31f*(wear-.5f)
                                       +.34f*(chip-.5f)+.22f*(fine-.5f)
                                       +.21f*(bed-.5f)+.17f*(grit-.5f)
                                       -.19f*pits-.41f*fissure-.32f*fracture
                                       -.17f*wash; // Brightness multiplier.
                            colour=baseColour*value+RGB(29,27,23)*quartz;
                            colour=V.Lerp(colour,RGB(91,75,52),oxide*.24f);
                            colour=V.Lerp(colour,RGB(119,117,57)*(.75f+.46f*grain),
                                          lichen*(shaft?.34f:.59f));
                            height=roughness*(.023f*(stone-.5f)+.023f*(wear-.5f)
                                  +.022f*(chip-.5f)+.012f*(fine-.5f)
                                  +.008f*(fleck-.5f)+.015f*(bed-.5f)
                                  +.007f*(rain-.5f)+.003f*(grit-.5f)
                                  -.016f*pits-.025f*fissure-.019f*fracture
                                  +.005f*lichen);
                            ao*=1-.31f*pits-.51f*fissure-.38f*fracture-.12f*(1-chip);
                            smooth=.115f+.108f*rain+.064f*bed+.13f*wash;
                            if(kind==5)
                            {
                                float flow=Fields.Run[q]; // Longitudinal runoff field.
                                float source=Ease(.71f,.94f,v); // Nesting edge proximity.
                                float length=.15f+.74f*Ease(.28f,.81f,flow); // Trail length fraction.
                                float reach=Ease(.925f-length,.995f-length,v); // Trail reach.
                                float streak=Ease(.57f,.76f,flow+.17f*(rain-.5f)); // Narrow trail coverage.
                                float spatter=Ease(.68f,.85f,.54f*fleck+.28f*chip+
                                                    .18f*grit); // Deposit speckle.
                                float deposit=Ease(.53f,.78f,.47f*wear+.29f*flow+
                                                    .24f*fleck); // Irregular ledge deposits.
                                float fade=Ease(.04f,.31f,v); // Ragged lower fade.
                                float stain=Sat(fade*(reach*(.76f*streak+.12f*spatter)
                                           +source*(.67f*deposit+.13f*spatter))); // Total cover.
                                colour=V.Lerp(colour,RGB(202,201,184)*(.82f+.31f*grain),stain);
                                height+=.0047f*stain;
                                smooth=Mix(smooth,.16f,stain);
                                ao=Mix(ao,.91f,stain*.54f);
                            }
                            break;
                        }
                        case 1:
                        case 2:
                        {
                            float kelp=Ease(.45f,.72f,.43f*wear+.32f*rain+.25f*chip); // Algal film.
                            float shell=Ease(.36f,.71f,.36f*fleck+.29f*chip+
                                             .21f*fine+.14f*grit); // Shell cover.
                            colour=V.Lerp(baseColour*(.62f+.36f*chip+.29f*grain+
                                          .21f*wear-.34f*crack),RGB(43,49,29),kelp*.64f);
                            height=.013f*(chip-.5f)+.011f*(fine-.5f)+
                                   .003f*(grit-.5f)-.018f*crack-.013f*split;
                            smooth=.51f+.25f*rain-.09f*chip;
                            ao=.91f-.37f*crack-.28f*split+.08f*chip;
                            if(kind==2)
                            {
                                float dry=.86f+.21f*stone+.15f*grain-.24f*crack; // Dry rock brightness.
                                colour=V.Lerp(baseColour*dry,RGB(171,168,151)*
                                              (.81f+.29f*grain),shell*.63f);
                                colour=V.Lerp(colour,RGB(114,112,90),kelp*.15f);
                                height+=.009f*shell;
                                smooth=.17f+.09f*rain;
                                ao=.94f-.31f*crack-.22f*split;
                            }
                            break;
                        }
                        case 3:
                        {
                            float cushion=.39f*tuft+.28f*wear+.21f*blade+.12f*grit; // Moss density.
                            float bare=Ease(.54f,.79f,.44f*stone+.34f*chip+.22f*bed); // Exposed stone.
                            colour=V.Lerp(baseColour*(.52f+.89f*cushion+.12f*grain),
                                          RGB(51,54,46)*(.75f+.46f*chip),bare);
                            float yellow=Ease(.48f,.73f,.48f*patch+.32f*lichen+.2f*grain); // Yellow colonies.
                            colour=V.Lerp(colour,RGB(146,125,52),Max(lichen*.58f,yellow*.73f));
                            height=.027f*(tuft-.5f)+.015f*(cushion-.5f)
                                  +.008f*(fine-.5f)+.004f*(grit-.5f)-.009f*bare;
                            ao=.67f+.31f*cushion-.18f*crack;
                            smooth=.15f+.12f*rain;
                            break;
                        }
                        case 4:
                        {
                            float straw=Ease(.52f,.77f,.35f*tuft+.28f*blade+
                                             .23f*chip+.14f*grit); // Dry stems.
                            float peat=Ease(.61f,.82f,.43f*wear+.31f*fleck+
                                            .26f*grit); // Exposed soil.
                            float cushion=Ease(.22f,.78f,.56f*tuft+.26f*chip+
                                               .18f*fine); // Tuft density.
                            colour=baseColour*(.98f+.43f*(cushion-.5f)
                                   +.34f*(blade-.5f)+.25f*(fine-.5f)
                                   +.22f*(grit-.5f)+.19f*(stone-.5f));
                            colour=V.Lerp(colour,RGB(131,119,59)*(.82f+.31f*grain),straw*.68f);
                            colour=V.Lerp(colour,RGB(62,52,35),peat*.79f);
                            colour=V.Lerp(colour,RGB(83,94,40),lichen*.34f);
                            height=.031f*(tuft-.5f)+.019f*(cushion-.5f)
                                  +.012f*(blade-.5f)+.008f*(fine-.5f)
                                  +.0047f*(grit-.5f)-.012f*peat;
                            ao=.66f+.22f*cushion+.12f*blade-.17f*peat;
                            smooth=.10f+.078f*rain;
                            break;
                        }
                        case 6:
                        {
                            float cover=Ease(.16f,.69f,.44f*wear+.26f*fleck+.3f*grit); // Deposits.
                            colour=V.Lerp(RGB(87,84,74),RGB(222,214,190),cover);
                            colour*=.86f+.29f*grain-.17f*crack;
                            height=.006f*(fine-.5f)+.002f*(grit-.5f)+.005f*cover-.009f*crack;
                            ao=.84f+.15f*cover-.21f*crack;
                            smooth=.14f+.066f*rain;
                            break;
                        }
                        case 7:
                        {
                            bool shed=surface==Red || surface==Old; // Siding flag.
                            bool fadedSheet=surface==Old; // Advanced paint wear flag.
                            bool residential=surface==Green || surface==Tile; // House roof flag.
                            float wave=.5f+.5f*Cos(Turn*32*u); // Corrugation.
                            float lap=1-Ease(.006f,.03f,Seam(3*u)); // Sheet overlap.
                            float joint=1-Ease(.009f,.016f,Seam(v)); // End joint.
                            float dx=Seam(6*u),dy=Seam(4*v); // Fastener distances, cycles.
                            float bolt=1-Ease(.00042f,.0023f,dx*dx+dy*dy); // Fastener coverage.
                            float edge=Max(lap,joint); // Edge exposure.
                            float corrosion=.26f*rain+.22f*wear+.18f*patch+.12f*grit+
                                            .14f*Fields.Run[q]+.18f*edge+.09f*(1-wave); // Rust field.
                            float rust=Ease(fadedSheet?.39f:.49f,
                                            fadedSheet?.68f:.77f,corrosion); // Rust coverage.
                            if(residential)rust*=.32f;
                            float faded=Ease(.26f,.76f,.35f*patch+.38f*rain+
                                              .27f*Fields.Run[q]); // Paint fading.
                            float peel=Ease(.59f,.8f,.42f*wear+.36f*fine+.22f*grit); // Paint loss.
                            V paint=shed?V.Lerp(RGB(91,35,29),RGB(149,76,60),faded):
                                         V.Lerp(RGB(69,76,79),RGB(137,133,119),faded); // Sheet colour.
                            if(fadedSheet)paint=V.Lerp(paint,RGB(116,86,72),.39f+.27f*rain);
                            if(surface==Green)paint=V.Lerp(RGB(48,82,59),RGB(74,125,81),faded);
                            if(surface==Tile)paint=V.Lerp(RGB(131,43,30),RGB(183,72,47),faded);
                            colour=paint*(.79f+.13f*wave+.07f*wear+.06f*grit-.14f*joint);
                            colour=V.Lerp(colour,RGB(116,62,37)*(.68f+.57f*grain),rust*.89f);
                            colour=V.Lerp(colour,RGB(105,105,93)*(.68f+.5f*rain),
                                          peel*(residential?.15f:fadedSheet?.83f:.52f));
                            colour=V.Lerp(colour,RGB(79,74,64),bolt);
                            height=.018f*wave+.003f*lap+.0017f*joint+.0028f*bolt
                                  +.00085f*(grit-.5f)+.0014f*rust-.0011f*peel;
                            metallic=(surface==Roof?.53f:.047f)*(1-rust);
                            metallic=Mix(metallic,.73f,bolt);
                            ao=1-.15f*edge-.083f*(1-wave);
                            smooth=.27f+.15f*wave+.08f*rain-.21f*rust-.05f*peel;
                            break;
                        }
                        case 8:
                        {
                            int boards=surface==Wood?16:7; // Boards per tile.
                            float plank=u*boards; // Board coordinate, cycles.
                            int id=(int)Floor(plank); // Board index.
                            float seam=1-Ease(.008f,.041f,Seam(plank)); // Board gap.
                            float dx=Seam(plank-.18f),dy=Seam(3*v); // Nail offsets, cycles.
                            float nail=1-Ease(.0009f,.0025f,dx*dx+dy*dy); // Nail coverage.
                            float fibre=Fields.Run[q]; // Wood fibres.
                            float line=.5f+.5f*Sin(Turn*(119*u+.43f*patch+.14f*wear)); // Growth rings.
                            float board=H(id,817); // Individual board tint.
                            float bleach=Ease(.43f,.78f,.5f*rain+.26f*wear+.24f*fibre); // Bleaching.
                            float check=(1-Ease(.011f,.049f,Seam(37*u+.29f*wear)))*
                                         Ease(.55f,.8f,rain); // Timber checks.
                            V timber=surface==Wood?V.Lerp(RGB(88,71,54),RGB(145,134,113),bleach):
                                                   V.Lerp(RGB(41,36,31),RGB(77,68,56),bleach); // Albedo.
                            colour=timber*(.68f+.21f*board+.18f*fibre+.11f*line+.09f*grit-
                                           .42f*seam-.27f*check);
                            colour=V.Lerp(colour,RGB(56,53,47),nail);
                            height=.0028f*(fibre-.5f)+.0017f*(line-.5f)+.001f*(grit-.5f)
                                  -.007f*seam-.0039f*check+.0016f*nail;
                            ao=1-.46f*seam-.23f*check;
                            metallic=.53f*nail;
                            smooth=(surface==Pile?.41f:.24f)+.14f*rain-.09f*seam;
                            break;
                        }
                        case 9:
                        {
                            float leak=Ease(.53f,.79f,.56f*rain+.22f*wear+.22f*patch); // Rain streaks.
                            float spall=Ease(.7f,.89f,.46f*wear+.32f*fine+.22f*grit); // Spalling.
                            float course=1-Ease(.003f,.026f,Seam(10*v+.028f*wear)); // Mortar.
                            colour=RGB(220,217,204)*(.88f+.10f*patch+.05f*grit-.17f*leak-.04f*course);
                            colour=V.Lerp(colour,RGB(133,126,109),spall);
                            height=.004f*(wear-.5f)+.002f*(fine-.5f)+.0015f*(grit-.5f)
                                  -.003f*spall-.001f*course;
                            ao=1-.14f*spall;
                            smooth=.19f+.12f*rain;
                            break;
                        }
                        case 10:
                        {
                            float rust=Ease(.51f,.77f,.37f*rain+.29f*patch+
                                            .22f*wear+.12f*grit); // Rust coverage.
                            colour=V.Lerp(RGB(48,54,57)*(.69f+.62f*grain),RGB(112,63,35),rust);
                            height=.0013f*(fine-.5f)+.0008f*(grit-.5f)+.0019f*rust;
                            metallic=.79f*(1-rust);
                            smooth=.41f+.21f*rain-.33f*rust;
                            break;
                        }
                        case 11:
                        {
                            float film=Ease(.45f,.8f,.61f*rain+.39f*wear); // Salt film.
                            colour=V.Lerp(RGB(25,40,48),RGB(64,81,85),film*.65f);
                            height=.00016f*(fine-.5f);
                            smooth=.9f-.29f*film;
                            break;
                        }
                        case 12:
                        {
                            float groove=1-Ease(.009f,.09f,
                                         Seam(9*u+.18f*Sin(Turn*7*v))); // Tread coverage.
                            colour=RGB(31,33,34)*(.76f+.37f*grain-.23f*groove);
                            height=.0007f*(grit-.5f)-.0034f*groove;
                            ao=1-.21f*groove;
                            smooth=.24f+.22f*rain;
                            break;
                        }
                        case 13:
                        {
                            float scuff=Ease(.61f,.84f,.46f*wear+.26f*fine+.28f*grit); // Paint scuff.
                            V paint=surface==Gear?RGB(48,104,105):RGB(206,78,32); // Equipment albedo.
                            colour=V.Lerp(paint*(.74f+.48f*grain),RGB(131,136,120),scuff);
                            height=.0012f*(fine-.5f)+.0009f*scuff;
                            smooth=.38f+.17f*rain-.14f*scuff;
                            metallic=.04f;
                            break;
                        }
                        case 14:
                        {
                            float twist=.5f+.5f*Cos(Turn*(11*u+4*v)); // Strand profile.
                            float fibre=.5f+.5f*Cos(Turn*(43*u+16*v+.1f*wear)); // Yarn profile.
                            colour=RGB(145,125,90)*(.57f+.24f*twist+.15f*fibre+.22f*grain);
                            height=.0027f*twist+.0006f*fibre+.00035f*grit;
                            ao=.79f+.21f*twist;
                            smooth=.2f+.14f*rain;
                            break;
                        }
                        case 15:
                        {
                            float fibre=.61f*blade+.39f*fine; // Feather detail.
                            colour=baseColour*(.95f+.1f*fibre);
                            height=.00036f*(fibre-.5f);
                            smooth=.13f+.08f*grain;
                            break;
                        }
                        case 16:
                        {
                            float clast=Fields.Clast[q]; // Signed embedded stone tint.
                            float pit=Fields.Pit[q]; // Vesicle coverage.
                            float lamina=Fields.Lamina[q]; // Fine bedding tint.
                            float part=Fields.Parting[q]; // Soft parting coverage.
                            float rich=Fields.Rich[q]; // Coarse bed coverage.
                            float speckle=.61f*grit+.39f*fleck; // Isotropic ash grain.
                            float stain=Ease(.48f,.79f,.38f*patch+.34f*wear+.28f*stone); // Weathering.
                            float streak=Ease(.48f,.79f,.42f*rain+.35f*wear+.23f*stone); // Mineral wash.
                            float joint=split*(.38f+.62f*wear); // Worn oblique joint.
                            float strength=1-.47f*rich; // Fine bedding visibility.
                            float value=1.004f+.17f*(speckle-.5f)+.13f*(fine-.5f)
                                       +.23f*(stone-.5f)+.17f*(wear-.5f)
                                       +strength*(.245f*(lamina-.5f)-.067f*part)
                                       +.031f*(rich-.5f)+.68f*clast-.29f*pit
                                       -.08f*stain-.13f*joint-.055f*streak; // Rock brightness.
                            colour=baseColour*value+RGB(10,9,7)*Max(0,clast);
                            colour=V.Lerp(colour,RGB(73,65,47),.12f*stain);
                            colour=V.Lerp(colour,RGB(99,69,43),.18f*streak);
                            height=.00145f*(grit-.5f)+.0027f*(fleck-.5f)
                                  +.0038f*(fine-.5f)+.0087f*(wear-.5f)
                                  +.009f*(stone-.5f)+.004f*(rain-.5f)
                                  +strength*(.0069f*(lamina-.5f)-.0032f*part)
                                  +Fields.Relief[q]-.009f*joint;
                            ao*=.98f-.39f*pit-.052f*(1-fine)-.15f*joint-.042f*part;
                            smooth=.105f+.065f*stone+.04f*Max(0,clast);
                            break;
                        }
                        case 17:
                        {
                            float mineral=.82f+.18f*stone+.14f*grain-.22f*crack; // Dark rock tint.
                            colour=baseColour*mineral;
                            height=.009f*(chip-.5f)+.006f*(fine-.5f)
                                  +.0018f*(grit-.5f)-.012f*crack;
                            ao=.1f-.035f*crack;
                            smooth=.12f+.07f*rain;
                            break;
                        }
                    }

                    relief[q]=height;
                    Colour[k]=Byte(colour.X);
                    Colour[k+1]=Byte(colour.Y);
                    Colour[k+2]=Byte(colour.Z);
                    Colour[k+3]=255;
                    Mask[k]=Byte(metallic);
                    Mask[k+1]=Byte(ao);
                    Mask[k+2]=255;
                    Mask[k+3]=Byte(smooth);
                }

                float dz=2*scale/n; // Physical derivative separation, m.
                for(int j=0;j<n;j++) // j is a texture row, pixels.
                {
                    int up=((j+1)%n)*n,down=((j+n-1)%n)*n; // Wrapped row offsets.
                    for(int i=0;i<n;i++) // i is a texture column, pixels.
                    {
                        int q=j*n+i,k=4*q; // Pixel and channel indices.
                        float dx=relief[j*n+(i+n-1)%n]-relief[j*n+(i+1)%n]; // U difference, m.
                        float dy=relief[down+i]-relief[up+i]; // V difference, m.
                        V normal=Unit(new V(dx,dy,dz),Z); // Tangent-space unit normal.
                        Normal[k]=Byte(.5f+.5f*normal.X);
                        Normal[k+1]=Byte(.5f+.5f*normal.Y);
                        Normal[k+2]=Byte(.5f+.5f*normal.Z);
                        Normal[k+3]=255;
                    }
                }
            }
        }
    }
}
