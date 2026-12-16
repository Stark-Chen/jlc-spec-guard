await eda.dmt_Project.waitForReady();
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project) throw new Error("Open the target project in this CLI session.");

const boardName = __CLI__.args.board;
const boards = project.data.filter(
  (item) => item.itemType === "Board" && (!boardName || item.name === boardName)
);
if (boards.length !== 1) throw new Error("Select exactly one board with --board.");
const board = boards[0];
const page = board.schematic?.page?.[0];
if (!page || !board.pcb) throw new Error("The board must contain a schematic page and a PCB.");

async function selectDocument(uuid) {
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  if (!tab || !await eda.dmt_EditorControl.waitForDocumentReady(tab, 10000)) {
    throw new Error("EDA could not open document " + uuid);
  }
  await eda.dmt_EditorControl.activateDocument(tab);
}

await selectDocument(page.uuid);
await eda.sch_Document.waitForAllDocsConsistent();
const file = await eda.sch_ManufactureData.getNetlistFile("spec-guard", "JLCEDA");
if (!file) throw new Error("The schematic netlist export is unavailable.");
const schematic = JSON.parse(await file.text());

await selectDocument(board.pcb.uuid);
const pcb = JSON.parse(await eda.pcb_Net.getNetlist("JLCEDA"));
if (schematic.projectId !== project.uuid || pcb.projectId !== project.uuid) {
  throw new Error("Netlist exports do not belong to the selected project.");
}

return {
  metadata: {
    project_id: project.uuid,
    board: board.name,
    schematic_id: board.schematic.uuid,
    pcb_id: board.pcb.uuid,
    editor_version: await eda.sys_Environment.getEditorCurrentVersion(),
  },
  schematic,
  pcb,
};
