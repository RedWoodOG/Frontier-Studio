"""Offline production procedures. Source links explain techniques. Project choices remain local."""
from pathlib import Path
import json
ROOT=Path(__file__).parent
SOURCES=json.loads((ROOT/'procedure_sources.json').read_text('utf-8-sig'))
NOTES=json.loads((ROOT/'source_notes.json').read_text('utf-8-sig'))
SOURCES['oldSave']=['Original save reference','https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine']
SOURCES['oldTravel']=['Original streaming overview','https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine']
OUTPUTS={'Equipment':('Modeling application and engine animation preview','One fitted sample and a master-to-play map'),
'Construction':('Editable modeling source and game camera','Neutral and gameplay views with a reuse decision'),
'Environmental interaction':('Input debugger and recording player','Matched input, contact, receiving end and message recording'),
'Persistence and recovery':('Storage debugger and isolated profiles','Recovery table for cancellation, failed writes, interruption and reload'),
'Travel':('Level editor and profiler','A crossing plan with eligibility, loading and return'),
'Platform packaging':('Build tools and archive reader','Input manifest, unpacked checks and repeatable build instructions')}
FAILURES=json.loads((ROOT/'production_failures.json').read_text('utf8'))
TRACKS={
'Equipment':('Build a wearable','How should the wearable move?',
 ('rigid','Move as one piece','A single attachment is simple but may clip a bending joint.','Fit the rigid section against a measured limb and set one bone-relative attachment.','Turn the forearm through both limits and check for sliding or penetration.'),
 ('flex','Bend with the character','Deformation takes more fitting work.','Separate rigid panels from flexible straps. Bind the latter to nearby joints and inspect weight transitions.','Compare straight, bent and twisted poses from the side and player camera.'),
 ['Preserve the sleeve, character rig and editable master. Mark joint centers, wrist clearance and the grip envelope.',
 'Block out one band at actual scale. Give buckles and straps visible anchors. Check the inner surface before adding trim.',
 'Use an offset socket for a rigid part or a weighted mesh for flexible material. Keep fasteners out of deformation zones.',
 'Export a copy. Check scale, material slots and skeleton at import. Test the equip input, raise, interrupt and lower. Check for orphan attachments.',
 'Capture neutral, side and gameplay views of the same pose. Record triangle and frame cost before fitting other characters.']),
'Construction':('Build a believable 3D model','What is breaking the illusion?',
 ('form','The shape looks wrong','Changing the outline may affect placement and collision.','Trace the reference silhouette and rebuild only the largest mismatched volume.','Overlay matched front and side outlines before adding materials.'),
 ('weight','It looks unsupported','Real contact may change proportions.','Trace the load to the ground. Add the bearing surface and make one joint explain how it is held.','Inspect contact, thickness and clearance from beneath and at player height.'),
 ['Preserve the editable original. Duplicate one prop. Mark one silhouette, support or contact fault at the intended distance.',
 'Make a plain gray sample from large volumes. Check its silhouette and side depth under fixed lighting.',
 'Add thickness at openings, overlaps at seams and bevels sized for the actual material. Stop where adjacent edges collide.',
 'Place wear where hands touch and moisture where water collects. Compare the same geometry in neutral and final materials.',
 'Check scale, pivot and collision. Match camera and lighting before and after in gray and in play. Record frame cost and wait for a reuse decision.']),
'Environmental interaction':('Show a physical consequence','Where should the player see the result?',
 ('near','At the control','Immediate feedback can obscure a distant consequence.','Drive one visible local response from the interaction state.','Try from either side and cancel once before activation.'),
 ('far','At the receiving object','A distant event may happen off camera.','Connect the source to the receiving object and delay confirmation until its changed state is visible.','Record the destination before, during and after operation with the prompt hidden.'),
 ['Trace input, hand motion, mechanism, recipient and message in one take. Mark the first missing link before changing anything.',
 'Trace reach and occlusion from the player. Use one target for highlighting and activation.',
 'Synchronize grip, resistance and release. Trigger the receiving state once and place sound at the event source.',
 'Check interruption before and after commitment, repeated input, departure and return. Restore completed changes without replaying rewards.',
 'Record a normal approach and a matched side view. Ask an uncoached player what changed before showing text.']),
'Persistence and recovery':('Protect established progress','Which moment establishes the new result?',
 ('earn','When the result is earned','A durable write may add latency.','Record the outcome and its unique grant before starting celebration.','Interrupt immediately before and after the grant. Count the reward after each reload.'),
 ('checkpoint','At a named checkpoint','Recent actions may be replayed.','Identify what stays temporary and show when the replacement is safe.','Interrupt on either side of the checkpoint and compare location, objectives and inventory.'),
 ['Use a disposable profile. Record the last valid location, durable facts, slot identifier and format version.',
 'Write a separate candidate. Check the save result, reopen it and compare critical fields before changing which record is primary.',
 'Exercise denied writes, interruption, bad data and an older format. Give retry or recovery without erasing the valid slot.',
 'Start a new journey and cancel it. Prove that both previous progress and its fallback can still be opened.',
 'Repeat in a fresh process. Retain the inputs, observed results and hashes of the untouched fallback.']),
'Travel':('Connect locations','Which travel rule applies across the game?',
 ('transition','Change locations at marked crossings','A loading break can interrupt exploration.','Define one transition contract for every destination, including refusal, save, load and return.','Exercise two different crossings with the same failure policy.'),
 ('stream','Walk through connected spaces','Keeping nearby areas ready consumes memory.','Choose a loading boundary, readiness signal and fallback when the destination is late.','Approach at maximum speed from both directions and measure stalls and missing collision.'),
 ['List each location, return point, prerequisite and closed route. Separate global travel rules from individual activation choices.',
 'Trace one request through interface, permissions, persistence and world loading. Preserve the existing owner where rules already agree.',
 'Hold departure until its save succeeds. Verify the destination is playable before committing arrival. Keep the previous durable record available.',
 'Exercise refusal, failure on either side, interrupted load, repeated input and Continue from a new process.',
 'Record one outward and return run. Compare a second entrance before promoting a local behavior into a global rule.']),
'Platform packaging':('Package a playable build','Who will run this package?',
 ('test','An internal tester','Diagnostics may expose development-only options.','Stage a diagnostic build and include reproduction instructions and a disposable profile.','Launch from an empty test directory and recover a usable log.'),
 ('candidate','A release reviewer','Development shortcuts may hide missing inputs.','Review the distribution configuration and explicitly list permitted maps and loose data.','Verify only intended entry points are available without the editor or source tree.'),
 ['Record the source revision, target device, toolchain, build configuration, required maps, runtime files and external dependencies.',
 'Build the target, cook required content, stage assets and loose files, then package. Keep each log tied to the candidate.',
 'For each declaration outside normal source folders, match hashes in staging and the extracted archive. Identify the runtime reader and exercise it without access to the source tree.',
 'Install into an isolated location. Launch offline without the editor, play the first route, save, close and reload.',
 'Check the prior version can be restored with its compatible data. Record the artifact hash. Distribution requires a separate decision.'])
}
def enrich(topics):
    workshop={}
    for row in (ROOT/'workshop.tsv').read_text('utf-8-sig').splitlines():
        name,material,make,connect,output=row.split('|')
        if name in workshop: raise ValueError('Duplicate method '+name)
        workshop[name]=dict(material=material,make=make,connect=connect,output=output)
    if workshop.keys()!=topics.keys(): raise ValueError('Workshop and system IDs differ')
    seen=set()
    for line in (ROOT/'production_steps.tsv').read_text('utf-8-sig').splitlines():
        if not line.strip():continue
        name,ids,start,recover,left,right=line.split('|')
        t=topics[name];seen.add(name)
        keys=ids.split()+{'Travel':['oldTravel'],'Persistence and recovery':['oldSave']}.get(name,[])
        method=workshop[name]
        tools,out=OUTPUTS.get(name,('Your existing '+t['group'].lower()+' tools',method['output']))
        t['method']=method
        t.update(commonFailure=FAILURES[name],tools=tools,deliverable=out,research=[dict(NOTES[i],url=SOURCES[i][1]) for i in keys],
                 support=dict(decisions='Studio suggestions',dependencies='Related topics, verify actual owners',manual='Worked procedure' if name in TRACKS else 'Authored procedure • project use unverified',builder='Draft brief only',failure='Suggested test',recovery='Proposed, untested',output='Proposed deliverable',research='Technique only'))
        t.update(costs=[left,right],sources=[SOURCES[i] for i in keys],start=start,recovery=recover,
                 depth='Extended procedure' if name in TRACKS else 'Practice guide',
                 steps=TRACKS[name][-1] if name in TRACKS else [method['make'], start, method['connect'], 'Bring back: '+out+'. '+t['check']],
                 title=TRACKS[name][0] if name in TRACKS else name)
    if seen!=set(topics):raise ValueError('Missing production topic')
def extend(name,qs,question):
    if name not in TRACKS:return qs
    title,prompt,a,b,steps=TRACKS[name]
    return [question('policy',prompt,steps[0],name,a,b)]+qs

