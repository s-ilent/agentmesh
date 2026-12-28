# Qualification evidence

- `qualification.json`: compact current and retained production qualification evidence.
  Check each named run and scope; historical tests are not fresh runs.
- `history.json`: filenames, byte lengths, SHA-256 digests and selected
  scalar metadata for historical raw reports removed from the current ZIP.
  This is an index, not a full copy of the original measurements.

Full logs and detailed reports are generated in the external output folder
specified by the agent. They are not accumulated in the source distribution.
