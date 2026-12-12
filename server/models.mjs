export const MODELS = Object.freeze({
  quick: process.env.SENTINEL_QUICK_MODEL || 'gemini-3.5-flash-lite',
  reasoning: process.env.SENTINEL_REASONING_MODEL || 'gemini-4-hydrogen',
  fallback: process.env.SENTINEL_FALLBACK_MODEL || 'gemini-3.8-flash',
  voice: process.env.SENTINEL_VOICE_MODEL || 'gemini-4-live',
});

export function routeTask(content, previousRoute, models=MODELS) {
  const text=String(content).trim();
  const followup=/^(yes|no|continue|go ahead|do it|try again|make it|change it|expand|revise|rewrite|that|this)\b/i.test(text)&&text.length<100;
  const complex=text.length>600 || /\b(plan|planning|goal|strategy|design|analy[sz]e|analysis|compare|explain|reason|research|document|report|essay|proposal|write|draft|debug|code|program|calculate|evaluate|step.by.step)\b/i.test(text) || (followup&&previousRoute==='reasoning');
  return {model:complex?models.reasoning:models.quick,route:complex?'reasoning':'quick',label:complex?'Planning & reasoning':'Everyday conversation'};
}

export function providerError(status) {
  const error=new Error(status===401||status===403?'The model connection was not authorized. Check your API key and account access in Settings.':status===429?'The model service reached its usage limit. Check your account quota or try again later.':status===503?'The model service is temporarily busy. Please try again shortly.':`The model request could not be completed (HTTP ${status}).`);
  error.providerStatus=status;
  return error;
}
