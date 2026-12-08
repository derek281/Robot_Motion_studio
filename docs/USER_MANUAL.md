# Workspace controls

1. Select an available robot in the header. Drag the viewport to orbit, scroll to zoom or right-drag to pan. Double-click robot geometry to select its link. The viewport toolbar changes camera and diagnostic overlays.
2. Set joint positions in the left panel. Revolute controls display degrees and prismatic controls display meters. Reset a single joint with its arrow or reset the whole pose. Use Lock to prevent accidental slider edits.
3. Save a named pose in **Poses**. Click a saved name to load it or use Update, Duplicate, Export and Delete. Enter a new name before Update to rename a saved pose. Mirror uses model-specific mappings.
4. Capture at least two keyframes with **+ Keyframe**. Click a keyframe or scrub the playhead to preview it. Drag a diamond or edit its Time field. Shift-click to select several, then use copy or delete. Undo with Ctrl+Z or redo with Ctrl+Shift+Z.
5. Choose interpolation and sample rate. Use the playback controls, loop and signed speed for forward or reverse preview. Use **Actions** to save or export the action. JSON files for the same model may be imported from either library tab.
6. Open **Inspect** to validate, view the derivative graph, identify links, solve a body-position target or retarget an action using a source-to-target body name mapping. Retime requires configured derivative limits. Simulate requires explicit position actuator mappings and reports tracking and actuator effort.

## Interface language

Use the language menu in the top bar to switch between English and Simplified Chinese. The browser remembers your choice.

Edit `frontend/public/locales/en.json` or `frontend/public/locales/zh-CN.json` to customize the interface text. Keep the keys and placeholders such as `{count}` intact and change the values. A frontend build copies both files into `frontend/dist/locales/`. For an already deployed Studio, edit the corresponding file in `frontend/dist/locales/` and reload the browser to see your changes. Preserve your edits in the source files before rebuilding.
