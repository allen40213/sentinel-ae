export function isWakePhrase(text){return /\bhey sentinel\b/.test(String(text).toLowerCase().replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' '));}
export function voiceCommand(text){
  const normalized=String(text).toLowerCase().replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' ').trim();
  if(/^(?:please )?(?:pause hands free|turn off hands free|stop listening)(?: please)?$/.test(normalized))return 'pause';
  if(/^(?:(?:no )?(?:can|could|will|would) you )?(?:please )?(?:end (?:the )?call|hang up|goodbye sentinel)(?: now)?(?: please)?$/.test(normalized))return 'end';
  return null;
}
