# Contributing

1. Select the matching hardware/software release directory. Never update an
   older release's manufacturing data to describe a different PCB.
2. For a hardware change, make a new revision directory, update the schematic
   and PCB together, regenerate BOM/CPL/Gerbers, DRC/ERC and the assembly drawings.
3. For a software change, preserve rollback and existing configuration data.
   Document dependencies, RPC ACLs, schema changes, defaults, and compatibility.
4. Run offline tests and release checks. Record any new test limitations.
   Hardware changes require separate bench and installed-system validation.
5. Update the release index/changelog and tag the actual release after review.
   Use generic samples instead of real addresses, VPN identities or credentials.
