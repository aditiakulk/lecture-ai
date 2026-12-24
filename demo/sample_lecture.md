# Pipelining and Hazards

A single-cycle processor finishes one whole instruction every clock cycle, so the clock has to be slow enough for the slowest instruction. In a basic RISC-V design that is usually a load, because it uses instruction memory, the register file, the ALU, data memory, and then the register file again.

Pipelining splits that work into stages. The classic design has five: fetch (IF), decode and register read (ID), execute (EX), memory access (MEM), and write back (WB). Registers between the stages hold each instruction's values, so five instructions can be in progress at once. Pipelining does not make any single instruction finish sooner. Latency stays about the same or gets slightly worse because of the pipeline registers. What improves is throughput: ideally one instruction completes per cycle, with a much shorter cycle.

The ideal case breaks when instructions depend on each other. These problems are called hazards, and there are three kinds.

A structural hazard happens when two instructions need the same hardware in the same cycle. If instructions and data shared one single-port memory, a fetch and a load could collide. Separate instruction and data memories avoid this.

A data hazard happens when an instruction needs a result that has not been written back yet. Suppose an add writes x5 and the very next instruction reads x5. The add's result reaches the register file in WB, but the next instruction reads its registers in ID, well before that. One fix is to stall, which wastes cycles. A better fix is forwarding: the result already exists at the end of EX, so extra muxes send it from the EX/MEM or MEM/WB pipeline register straight to the ALU inputs.

Forwarding cannot fix everything. A load does not have its data until the end of MEM. If the next instruction needs that value in EX, it would need it one cycle before it exists. This is the load-use hazard. The hazard detection unit stalls the pipeline for one cycle by holding the PC and the IF/ID register and inserting a bubble into EX. After that, forwarding from MEM/WB works. Compilers can often avoid the stall by moving an unrelated instruction in between.

If both EX/MEM and MEM/WB hold a value for the same register, the forwarding unit has to pick EX/MEM, because it is the more recent one. Register x0 is always zero, so a result headed for x0 is never forwarded.

A control hazard comes from branches. The processor keeps fetching before it knows whether a branch is taken. If the branch is resolved in EX, two younger instructions are already in the pipeline when the outcome is known. The simplest policy is predict-not-taken: keep fetching in order, and if the branch turns out to be taken, flush those two instructions by turning them into bubbles. Resolving branches in ID cuts the penalty to one cycle, but needs an earlier comparator and more forwarding paths.

Performance is measured in cycles per instruction. An ideal pipeline has a CPI of 1, and hazards add to it. For example, if 20 percent of instructions are loads, and 40 percent of those are followed right away by a dependent instruction, load-use stalls add 0.2 times 0.4 times 1, which is 0.08. If 15 percent of instructions are branches, 60 percent of them are taken, and a taken branch costs two cycles, control hazards add 0.18. The total CPI is 1.26.
