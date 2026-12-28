"""Offline design starters. These are editorial examples, not an approval or a release gate."""
# Question, two selectable approaches, related work, one observable test.
STARTERS="""Where should players land when they open the game?|Resume where they left off|Offer a title screen first|Game state, Persistence and recovery|Close during startup and verify the next launch reaches a playable state
What should happen when the game loses focus?|Pause the game|Keep the world running|Application interruption, Game state|Switch away mid-action and check elapsed time on return
What should happen behind a menu?|Freeze the action|Keep time moving|Input management, Travel|Open two menus and close them in reverse order. Check that time resumes once
How should players learn the controls?|Teach each action in play|Offer a practice room|Accessibility, Interaction|Remap a button and check both the action and the on-screen prompt
Where should preferences follow the player?|Keep them on this device|Attach them to a profile|Accessibility, Persistence and recovery|Switch profiles and check audio and display changes separately
When should progress become permanent?|Save at clear milestones|Let players choose a slot|Game state, Error recovery|Interrupt a replacement write and recover the previous checkpoint
How should the next scene appear?|Load behind a transition|Stream the next area in advance|Travel, Resource management|Cross the boundary twice and check for duplicate actors
How should players change locations?|Use an entrance|Choose a destination on a map|Story progression, Persistence and recovery|Block a departure, then retry and return to the starting point
What can be unloaded between rooms?|Release unused room content|Keep nearby rooms ready|Scene management, Performance profiling|Return through three rooms and compare memory with the first visit
When should the language change?|Apply immediately|Apply on reopening the game|Settings and configuration, Accessibility|Switch to a longer translation and inspect every button at small widths
How should players notice important signals?|Add captions and shapes|Offer adjustable sounds and contrast|Input management, Settings and configuration|Play one encounter without audio and again without color cues
What should players see after a failed operation?|Offer a safe retry|Return to the last working state|Persistence and recovery, Game state|Fail a request twice and verify the third attempt cannot duplicate its result
How should movement feel when players stop?|Stop immediately|Ease to a stop|Animation coordination, Physics|Release movement on stairs and slopes and check foot contact
How should the camera handle a wall?|Move closer to the player|Fade the obstruction|Character movement, Accessibility|Back into a corner while turning and keep the character visible
How should nearby objects respond?|Show a button prompt|Act on contact|Input management, Animation coordination|Stand between two targets and confirm only the intended one responds
What happens when a hit lands?|Lose health immediately|Let armor absorb the first hit|Equipment, Animation coordination|Compare the same hit with and without armor and check that damage occurs once
When can players reuse a power?|Wait for it to recharge|Spend a limited resource|Progression, Input management|Interrupt activation and check the cost and cooldown
How should gear affect the character?|Change appearance only|Change abilities as well|Inventory, Character customization|Equip, unequip and reload to check for persistent bonuses
How much can the player carry?|Use a fixed number of slots|Limit by weight|Equipment, Trading|Fill the inventory and attempt a pickup. The item must remain recoverable
How should the character grow?|Reward milestones|Let players spend points|Abilities, Unlocks|Reload after an upgrade and verify its effect applies once
What should happen if an action is interrupted?|Finish the movement first|Blend into the next action|Character movement, Interaction|Interrupt a reach halfway through and check hand contact and control
How much of the character can change?|Offer complete looks|Let players mix individual pieces|Equipment, Animation coordination|Combine the largest pieces and inspect bending and clipping
How should players enter a level?|Start at one entrance|Use the previous exit to choose a spawn|Travel, Navigation|Approach from both sides and check facing and footing
What changes when a player repairs something?|Change its appearance|Change how the surroundings work|Persistent world changes, Interaction|Observe the downstream effect before showing a success message
How should weather change?|Follow a planned sequence|Respond to local conditions|Time progression, Performance profiling|Enter shelter during rain and verify water and audio transitions
What advances the clock?|Active play only|Real time between visits|Weather, Persistent world changes|Pause and reopen after a known interval and compare world time
How should players find a route?|Use landmarks and sightlines|Offer a map marker|Level management, Discovery|Ask a new player to reach the goal without coaching and record wrong turns
How should enemies search for a player?|Follow a patrol until alerted|Investigate sights and sounds|Navigation, Spawning|Break line of sight and watch when the search ends
When should new actors appear?|Place fixed encounters|Respond to nearby players|Artificial intelligence, Performance profiling|Leave and reenter a spawn area and check population limits
How should objects move when touched?|Use authored movement|Simulate mass and collisions|Interaction, Character movement|Push the same object at different frame rates and compare contact
Where may players build?|Offer marked locations|Allow free placement with validation|Inventory, Persistent world changes|Try overlapping pieces and check that rejected placement costs nothing
Which changes should survive leaving an area?|Remember every change|Remember selected landmarks|Persistence and recovery, Travel|Change a door and a resource, then return after a restart
How should conversations progress?|Follow a written exchange|Let the player choose replies|Character relationships, Story progression|Interrupt a line and return without skipping a required choice
How should objectives become available?|Offer a fixed sequence|Allow discovery in any order|Dialogue, Journals|Complete a step early and verify the quest still resolves
What advances the story?|Require a particular action|Allow several paths to a milestone|Quests, Travel|Reach the milestone using every permitted path and check the next scene
How long should choices matter?|Change the immediate scene|Carry consequences into later regions|World history, Character relationships|Load a save after opposing choices and compare later dialogue
How should characters remember the player?|Track individual trust|Use faction reputation|Dialogue, Trading|Help one character and check who else changes their response
What should happen when players skip a scene?|Jump to the end state|Offer a short recap|Story progression, Input management|Skip during a camera cut and check control and story progress
How should a discovery be recorded?|Add a journal entry|Mark a map location|Journals, Navigation|Visit twice and verify the clue is awarded once
How should players revisit clues?|Keep a chronological log|Group entries by objective|Discovery, Accessibility|Find an old clue after updating the active objective
What should the world remember?|Track major decisions|Record local events by region|Branching decisions, Persistent world changes|Return to a changed settlement after loading an earlier branch
How should money be shared?|One wallet per character|One shared account|Purchasing, Persistence and recovery|Earn and spend on two characters and reconcile both balances
When should a purchase be final?|Confirm before spending|Offer a limited undo|Currency, Inventory|Interrupt a purchase and check both the balance and item
When should rewards arrive?|Grant at completion|Require a claim action|Currency, Reward settlement|Repeat the completion event and confirm one award
What opens new content?|Complete a challenge|Reach a progress threshold|Progression, Level management|Cross the threshold, reload and revisit the previous level
How should challenge change?|Offer fixed settings|Adapt after repeated failures|Progression, Accessibility|Compare the same encounter before and after a failure streak
How should players make items?|Choose a known recipe|Experiment with ingredients|Inventory, Interaction|Cancel midway through one recipe and verify the ingredient count
How should exchanges work?|Use fixed prices|Allow negotiated offers|Currency, Inventory|Fill one inventory and make sure the other party keeps its goods
When should an item be used up?|On activation|When its effect succeeds|Inventory, Health and damage|Use a healing item at full health and check the count
What earns recognition?|A single milestone|Accumulated actions|Progression, Persistence and recovery|Repeat a completed milestone offline and check for a second award
How should a board start?|Use hand-built layouts|Generate from a repeatable seed|Board solvability, Difficulty|Recreate a board from the same seed and compare valid moves
Which pieces can form a match?|Straight lines|Connected groups|Move validation, Objective tracking|Test a corner, a diagonal and the smallest allowed group
When can players act during a chain?|Wait until pieces settle|Allow moves in stable regions|Move validation, Touch interaction|Start a move during a fall and account for every removed piece
What happens to an invalid move?|Return pieces immediately|Explain the restriction first|Matching rules, Touch interaction|Attempt an invalid move and check the remaining turn count
What happens when no moves remain?|Reshuffle for free|Offer a restart|Board generation, Hints|Force a dead board and verify a legal move after recovery
When should a hint appear?|Only on request|After a pause|Board solvability, Accessibility|Change the board while a hint is visible and dismiss the stale suggestion
How should goals be displayed?|Show remaining counts|Highlight the next target|Matching rules, Rewards|Reach two goals in one chain and finish only once
When is a win permanent?|Commit on the winning move|Commit at a confirmed claim|Persistence and recovery, Rewards|Quit at the commitment point and confirm the reward exactly once after reopening
What should survive a phone call?|Restore the exact turn|Resume the last completed turn|Game lifecycle, Persistence and recovery|Background during a move and relaunch from a cold start
How should fingers select pieces?|Tap a target|Drag toward a neighbor|Input management, Move validation|Start between targets and release outside the board without spending an unintended move
How should a narrow screen adapt?|Reflow the controls|Scale the play area|Touch interaction, Accessibility|Check the smallest screen with text enlarged and buttons near the edges
Which copy should artists edit?|Keep one linked source|Publish versioned exports|Content validation, Version compatibility|Reimport a copy and compare scale, materials and runtime placement
When should missing content stop work?|Block import|Block packaging|Asset importing, Platform packaging|Remove a required file in a fixture and confirm the report names its consumer
How should builds differ?|Use named profiles|Share defaults with platform overrides|Development tools, Platform packaging|Compare debug flags and required inputs across two profiles
How should a build be delivered?|Create a self-contained package|Deliver a base game with optional data|Build configuration, Release management|Install on a clean profile and open the first level without editor files
Who can use testing shortcuts?|Limit to development builds|Use a separate test launcher|Build configuration, Release management|Try every review switch in a release build and verify normal controls
Where should performance be measured?|Repeat a fixed route|Capture the busiest encounter|Resource management, Device adaptation|Measure frame time and memory before and after one change on the same device
Who receives a new build first?|Start with a small test group|Release to all supported users|Version compatibility, Patch management|Install, launch and roll back the release candidate on a clean profile
How should older progress be handled?|Migrate a copy|Keep a compatible reader|Persistence and recovery, Patch management|Open an old save and verify its original remains recoverable after a failed update
What happens if an update stops midway?|Resume the download|Restore the previous installation|Release management, Version compatibility|Disconnect during installation and verify one complete version still launches"""


SOURCES={
 'Travel':[['Epic Games, Level Streaming Overview','https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine']],
 'Persistence and recovery':[['Epic Games, Saving and Loading Your Game','https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine']]}
def enrich(topics):
    for (title,info),line in zip(topics.items(),STARTERS.splitlines(),strict=True):
        question,a,b,related,check=line.split('|')
        info.update(question=question,alternatives=[a,b],related=related.split(', '),check=check,
                    sources=SOURCES.get(title,[]),depth='Source-backed starter' if title in SOURCES else 'Planning starter')

TRAVEL=[
 dict(key="method",question="How should players travel between locations?",choices=[
 ["Keep current travel","Keep the route and how players use it."],
 ["Walk straight through","Keep control while the next area loads. Check memory use and visible pauses."],
 ["Use an entrance","Make the crossing deliberate. Show where it leads before players enter."],
 ["Choose from a map","Give players a clear way to return. Decide which places the map reveals."],
 ["Unlock fast travel","Require a first visit. Remember which places the player has discovered."],
 ["Combine methods","Pick at least two approaches for different parts of the journey."]]),
 dict(key="failure",question="What if the game can’t save before the player leaves?",choices=[
 ["Stay and offer a retry","Explain the problem, keep the player here and let them try again."],
 ["Stay and explain","Keep the player here. They can try the entrance again later."],
 ["Allow travel after a warning","Ask first. If the game closes, the player may lose changes since the last save."],
 ["Decide later","Leave this question open. No change to the current safeguards."]]),
 dict(key="return",question="What should players find when they return?",choices=[
 ["Leave everything as it was","Remember changes across visits."],
 ["Refresh enemies and resources","Repopulate selected encounters and supplies."],
 ["Keep repairs and construction","Preserve the work players put into the location."],
 ["Let the world change","Advance local events while players are away."],
 ["Choose separately","Define what happens to repairs, enemies and supplies."]])]

def build(topic,answers,topics,scan):
    if topic not in topics or not isinstance(answers,dict):raise ValueError('Select a system and direction.')
    if any(not isinstance(v,str) or len(v)>1200 for v in answers.values()):raise ValueError('Keep each answer under 1,200 characters.')
    spec=topics[topic]
    def need(k):
        if not answers.get(k,'').strip():raise ValueError('Choose an answer or describe your own direction.')
        return answers[k].strip()
    method=need('method')
    failure=need('failure')
    check=spec['check']
    fields=dict(owner=topic,dependencies=', '.join(spec['related']),purpose=spec['question'],
                requirements=method,failure=failure,verification=check,
                next='Try this in one isolated example. Compare the player experience before and after. '+check)
    if topic=='Travel':
        if method=='Combine methods':method+=' — '+need('combination')
        back=need('return')
        if back=='Choose separately':back+=' — '+need('rules')
        response=next((x[1] for x in TRAVEL[1]['choices'] if x[0]==failure),failure)
        fields.update(owner='Travel coordinates the crossing. Story checks access, the world checks arrival and persistence protects progress.',
            inputs='Requested destination, unlocked paths and last confirmed checkpoint',
            outputs='Arrival position, return state and checkpoint result',consumers='Menu, story and world',
            requirements=method+'. On return, '+back[0].lower()+back[1:]+'.',
            failure=response+' If loading fails, recover the last valid location.',
            concerns='Leaving without a save risks progress loss.' if failure=='Allow travel after a warning' else '',
            verification='Try the crossing, force a save failure and inspect the message. '+response+' Then complete a round trip and reopen the game. Check the return rule. '+back+'.',
            next='Prototype one crossing on a disposable profile. Capture departure, a failed attempt, arrival and return. Keep existing save identifiers.')
    elif topic=='Persistence and recovery':
        fields.update(owner='Persistence and recovery',requirements='Remember '+need('remember')+'. Save when players choose this rule — '+method+'.',
            verification='Start with known progress on a disposable profile. '+check+'. Relaunch twice and compare '+answers['remember']+'.',
            next='Make one recoverable checkpoint. Stop the game during a write and test an unreadable replacement. Keep the last readable save intact.')
    elif answers.get('outcome'):fields['requirements']+='\n'+answers['outcome']
    facts=[f for f in (scan or {}).get('findings',[]) if f['system']==topic]
    if topic=='Travel' and (scan or {}).get('active')=='outputs/SampleLevel/SampleBlockout.uproject':
        fields['next']+=' Use the marked gate and the lift return. Leave North Junction and West District closed.'
    fields['implementation']='\n'.join(f['title'] for f in facts) or 'No implementation established by this inspection.'
    fields['evidence']='\n'.join(x for f in facts for x in f['refs']) or 'Awaiting an observed example.'
    if 'Decide later' in answers.values():fields['concerns']='Open decision. Resolve it before approval.'
    return fields

