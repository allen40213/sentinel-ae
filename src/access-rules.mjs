const guidance = {
  'button-name':['Button without a clear name','4.1.2','Use the controls list to find a named alternative. Check nearby instructions. Do not press an unknown button.','Use a native button with an accurate visible action name. Give an icon-only button an equivalent accessible name. Check Enter, Space and focus.'],
  'link-name':['Link without a clear name','2.4.4','Search the reading view for a descriptive link to the same destination. Ask for the official address if uncertain.','Give the link descriptive text that identifies the destination in context. Check the screen reader link list.'],
  label:['Field without a clear label','3.3.2','Check the instructions and errors before entering anything. If the intended field is uncertain, ask for an accessible form.','Associate a visible label with the input. Connect required format and errors programmatically. Check the announced name when focusing the field.'],
  'image-alt':['Image without a text alternative','1.1.1','Look for a caption, transcript or surrounding text in the reading view. Ask for a description if the image carries essential information.','Provide equivalent alternative text for informative images or empty alt for decorative images. Verify the same information is available without images.'],
  'color-contrast':['Low text contrast','1.4.3','Use the high-contrast reading view below or increase the text size.','Adjust both foreground and background. Check at least 4.5 to 1 for normal text and 3 to 1 for large text where applicable. Retest each interaction state.'],
  'heading-order':['Heading level skipped','1.3.1','Use the headings list in document order or search for your task.','Check that heading levels reflect the content structure. Verify the outline using heading navigation.'],
  'empty-heading':['Empty heading','1.3.1','Search the text that follows the heading.','Give the heading meaningful text or remove empty formatting markup. Retest by heading.'],
  'aria-hidden-focus':['Focusable item hidden from assistive technology','4.1.2','Use the named controls list. If focus disappears, try Shift Tab to return. Avoid activating anything unidentified.','Keep interactive controls exposed while usable. Remove inactive content from the focus sequence. Retest forward and backward navigation.'],
  'aria-input-field-name':['Custom field has no accessible name','4.1.2','Check the surrounding instructions before entering data. Ask for a labeled alternative.','Prefer a labeled native control. Verify the accessible name, value and role with a screen reader.'],
  'aria-toggle-field-name':['Switch or checkbox has no accessible name','4.1.2','Look for a named alternative. Do not change an unidentified setting.','Provide a persistent accessible name and expose checked state. Verify both states with keyboard and speech.'],
  'select-name':['Selection list has no clear label','4.1.2','Check the nearby instructions before choosing an option.','Associate the select with a visible label. Verify its name separately from its current choice.'],
  'tabindex':['Custom keyboard order','2.4.3','Try the headings or controls view to recover your place. Move back with Shift Tab if safe.','Check whether tab order preserves meaning. Use logical DOM order in place of positive tabindex. Retest in both directions.'],
  'keyboard':['Keyboard access needs review','2.1.1','Try the named controls list, or ask for an equivalent keyboard path. Avoid guessing at shortcuts.','Test the complete task with the keyboard. Use native interactive controls, support activation and restore focus when dialogs close.'],
  'manual':['Something else is blocking me','Manual review','Search for the next instruction, error or named control. If none is available, ask the owner for an accessible alternative.','Reproduce the task with the reported access method. Compare visible instructions, accessible names, focus order and state changes. Restore an equivalent path and retest with the reporter.']
};

export const rules=Object.keys(guidance).filter(r=>r!=='manual'&&r!=='keyboard');
export function present(data,source){
  const issues=data.findings.map(f=>({...advice(f.rule,source,f.count,f.uncertain),places:f.places}));
  return {source,issues,items:data.items,limited:data.limited,at:Date.now()};
}
export function advice(rule, source='browser', count=1, uncertain=false) {
  const [name,criterion,help,fix]=guidance[rule];
  const manual=rule==='manual'||rule==='keyboard';
  const evidence=manual?'User report':source==='mac'?'Possible barrier in partial Mac accessibility data':
    uncertain||['heading-order','tabindex'].includes(rule)?'Needs manual verification':'Automated check';
  const scope=source==='mac'?'Mac accessibility tree':'web page';
  const repair=source==='mac'&&!manual?'Expose an accurate name, role and state through the platform accessibility API. Check VoiceOver navigation and keyboard input on the original control.':fix;
  const report=[evidence+' — '+name+'.',manual?'Describe the blocked task using fictional data.':'On the checked '+scope+', '+count+' possible instance(s). Confirm against a test account with no private information.',
    'Expected: I can identify the next step and complete it independently.',
    'Reproduce: Inspect the affected step using keyboard and screen reader navigation. Compare the visible content with the names and states announced.',
    'Suggested repair: '+repair,
    'Retest: Repeat the original task and confirm the result with someone who uses the affected access method.',
    manual?'Manual evaluation requested.':'Reference for review: WCAG '+criterion+(source==='mac'?' (informative for native software).':', axe-core rule '+rule+'.')].join('\n\n');
  return {rule,name,criterion,help,fix:repair,count,evidence,report};
}

// Runs in an isolated Chromium world. No DOM source, input values or URLs are returned in reports.
export async function inspect(rules,engine=globalThis.axe) {
  const clean=s=>String(s||'').replace(/\s+/g,' ').trim().slice(0,400);
  const items=[];
  const elements=document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading],p,li,figcaption,td,th,label,[role=alert],[role=status],[aria-invalid=true],button,a[href],input,textarea,select,[role=button],[role=link],summary');
  const visible=el=>el.getClientRects().length&&getComputedStyle(el).visibility==='visible'&&!el.closest('[hidden],[inert],[contenteditable],[type=password]');
  for(const el of Array.from(elements).slice(0,800)){
    if(!visible(el))continue;
    const kind=el.matches('[role=alert],[role=status],[aria-invalid=true]')?'Errors and updates':
      el.matches('h1,h2,h3,h4,h5,h6,[role=heading]')?'Headings':
      el.matches('a,button,input,textarea,select,[role=button],[role=link],summary')?'Controls':'Text';
    const field=el.matches('input,select,textarea');
    const text=clean(el.getAttribute('aria-label')||el.labels?.[0]?.innerText||(field?'':el.innerText)||el.title);
    if(text)items.push({kind,text});
  }
  const result=await engine.run(document,{runOnly:{type:'rule',values:rules},iframes:false,reporter:'v2',resultTypes:['violations','incomplete'],preload:false});
  return {items,limited:elements.length>800,findings:[...result.violations,...result.incomplete].map(v=>({
    rule:v.id,count:v.nodes.length,uncertain:result.incomplete.includes(v),
    places:v.nodes.slice(0,4).map(n=>String(n.target.join(' ')).slice(0,100))
  }))};
}
