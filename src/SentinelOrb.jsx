import React from 'react';

export default function SentinelOrb({mini=false,speaking=false,energy=0}){
  return <div className={`sentinel-orb${mini?' mini':''}${speaking?' speaking':''}`} style={{'--voice-energy':Math.min(1,Math.max(0,energy))}} aria-hidden="true"><div className="fog-halo"/><div className="fog-cloud fog-one"/><div className="fog-cloud fog-two"/><div className="fog-cloud fog-three"/><div className="fog-core"/></div>;
}
