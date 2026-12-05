// Original offline C ABI adapter for STK Bowed 4.6.2; no samples or scores.
#include "Bowed.h"
#include <cmath>
extern "C" int two_stk_bowed(int n, double sr, const double* hz,
 const double* pressure, const double* position, const double* velocity, double* out) {
  if(n<=0||sr!=44100||!hz||!pressure||!position||!velocity||!out) return 1;
  try {
    stk::Stk::setSampleRate(sr);
    stk::Bowed bowed(140.0);
    bowed.setFrequency(hz[0]);
    bowed.controlChange(2,pressure[0]*128);
    bowed.controlChange(4,position[0]*128);
    bowed.startBowing(.85,.003);
    for(int i=0;i<n;i++){
      if(!std::isfinite(hz[i])||hz[i]<140||hz[i]>1600||
         pressure[i]<0||pressure[i]>1||position[i]<.05||position[i]>.30||
         velocity[i]<0||velocity[i]>1) return 2;
      if(i%8==0){
        bowed.setFrequency(hz[i]);
        bowed.controlChange(2,pressure[i]*128);
        bowed.controlChange(4,position[i]*128);
        bowed.controlChange(100,velocity[i]*128);
      }
      out[i]=bowed.tick();
      if(!std::isfinite(out[i])) return 3;
    }
    return 0;
  } catch(...) {return 4;}
}
