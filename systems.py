"""Offline systems catalogue. Defaults are questions and examples, never project requirements."""
GROUPS={
"Application":"Startup and shutdown|Game lifecycle|Game state|Input management|Settings and configuration|Persistence and recovery|Scene management|Travel|Resource management|Localization|Accessibility|Error recovery",
"Player":"Character movement|Camera control|Interaction|Health and damage|Abilities|Equipment|Inventory|Progression|Animation coordination|Character customization",
"World":"Level management|Environmental interaction|Weather|Time progression|Navigation|Artificial intelligence|Spawning|Physics|Construction|Persistent world changes",
"Narrative":"Dialogue|Quests|Story progression|Branching decisions|Character relationships|Cinematics|Discovery|Journals|World history",
"Economy":"Currency|Purchasing|Rewards|Unlocks|Difficulty|Crafting|Trading|Consumables|Achievement tracking",
"Puzzle and mobile":"Board generation|Matching rules|Cascade resolution|Move validation|Board solvability|Hints|Objective tracking|Reward settlement|Application interruption|Touch interaction|Device adaptation",
"Production":"Asset importing|Content validation|Build configuration|Platform packaging|Development tools|Performance profiling|Release management|Version compatibility|Patch management"}
TOPICS={}
for group,names in GROUPS.items():
    for name in names.split('|'):
        TOPICS[name]=dict(group=group,question="What should "+name.lower()+" let the player or team do?",example={
            "Player":"Check what happens if the action is interrupted and repeated.",
            "Application":"Repeat after a cold start and a failed request.",
            "Narrative":"Revisit the scene after a different decision. Check which choices persist.",
            "Economy":"Repeat a request after a timeout. Check that balances change only once.",
            "Production":"Reproduce the result from a separate working copy and record the version.",
            "Puzzle and mobile":"Pause halfway through a move and reopen on the target device.",
            "World":"Leave the area and return. Check what should persist or reset."}[group])
for name,question,example in [
 ("Persistence and recovery","What progress must survive a restart?","Preserve valid progress until the replacement can be reopened. Test interruption before and after committing, failed writes and damaged data."),
 ("Travel","Which destinations can players reach, and who decides?","Block departure when saving fails. Verify arrival, then reload from both sides."),
 ("Development tools","Which shortcuts should only testers have?","Check each development switch against a packaged release and compare the starting player and camera."),
 ("Asset importing","Which editable file produces the asset seen in game?","Reimport a copy and confirm scale, references and appearance at player distance."),
 ("Build configuration","Which settings and files must travel with a build?","Compare required files in a clean package and exercise the actual consumer."),
 ("Reward settlement","When does a reward become permanent?","Interrupt before and after settlement. Reload twice and check for both loss and duplication."),
 ("Inventory","Who owns an item when it changes hands?","Interrupt a transfer. Verify the total count and ownership after reload."),
 ("Quests","Which event can advance a quest?","Repeat the event and verify that it cannot award completion twice."),
 ("Input management","Which action has priority if two controls conflict?","Open the menu mid-action. Ensure the input cannot trigger both choices.")]:
    TOPICS[name].update(question=question,example=example)
FIELDS={"purpose":"Player or team outcome","owner":"Responsible system","implementation":"Current implementation","inputs":"Inputs","outputs":"Outputs","dependencies":"Depends on","consumers":"Used by","requirements":"Required behavior","concerns":"Open concerns","failure":"Failure and recovery","verification":"How to verify","evidence":"Evidence and limits","next":"Next assignment"}
SAVE={
 "remember":["Player location","Inventory","Completed objectives","Story decisions","Abilities","Buildings","Environmental changes","Defeated enemies","Currency and rewards","Unfinished interactions","Accessibility preferences","World simulation"],
 "when":["Objective completed","Before travel","Reward earned","Purchase completed","Checkpoint reached","Timed interval","App interrupted","Manual request"],
 "risks":["Write fails","Unexpected shutdown","Unreadable save","New game","Format changes","Storage unavailable","Older version"]}
FLOW=[
 ["Player requests travel","The menu passes the requested destination to a coordinator."],
 ["Check permission","Ask story, survival and world systems whether the route is available. Explain a refusal and stay here."],
 ["Preserve progress","Ask persistence to save. Stay here on failure."],
 ["Load the destination","The world confirms arrival. Recover the old checkpoint if loading fails."],
 ["Record arrival","Verify that the new checkpoint can be reopened."]]
import procedures
procedures.enrich(TOPICS)
import practice
practice.enrich(TOPICS)
def library():
    return dict(topics=TOPICS,journey=procedures.TRAVEL,fields=FIELDS,save=SAVE,travel=FLOW)

