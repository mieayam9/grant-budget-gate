# Studio Dev reproducibility record

Network: GenLayer Studio Dev (chain ID 61997), Normal (Full Consensus).
Source SHA-256 (Python file): `5e52ff5fe38cda8d23f37448d1d46ef0724d49cd278cf88c56c550e58571c292`.
The echo endpoint serves a synthetic budget for grant `g`, revision 1,
currency label USD, and one line of 2 minor units in category `x`. These
inputs are test data, not a real funding decision. The contract holds no
funds and has no transfer method.

## Studio: rejection above the caps

- [Contract](https://explorer-studio-dev.genlayer.com/address/0x3f3e9953c02c6Cd8836ec68d31dBd9c35AeaA796)
- [Deployment, finalized](https://explorer-studio-dev.genlayer.com/tx/0x36c7898e9e3608c978b123ec763be56c5f84edfff0e0a9255586fda3ddff2475)
- [Review, finalized](https://explorer-studio-dev.genlayer.com/tx/0x048082a02d7c231bcf76fe456e600f3ba7baca9a33166759d5cc3969580bf3bb)

Finalized `get_report(1)` recorded `rejected`, with `total_minor = 2` and
both `total_limit` and `category_limit` exceeded by 1 minor unit. The
transaction itself succeeded; budget rejection is the contract's decision.

## Studio: approval exactly at the caps

The same source code and unchanged synthetic input were used. For this
separate instance the total cap and the cap for category x were each 2.

- [Contract](https://explorer-studio-dev.genlayer.com/address/0xd03D951fDCa9e3631ecC0e1F78E840C93C1F2b04)
- [Deployment, finalized](https://explorer-studio-dev.genlayer.com/tx/0x45fa06bd5d890dea1312010dc477f813523db77168b84e71456e443f28f943ec)
- [Review, finalized](https://explorer-studio-dev.genlayer.com/tx/0xe80e7c210c94547db5fd3d80f258e5f60e35267e9c46f2df03423c34de6edaf3)

Finalized get_report(1) returned approved, total_minor = 2, by_category
= {"x": 2}, and violations = []. Equality with either cap is permitted.

## Separate local evidence

The GLSim replay verifies a rejected first revision followed on the **same**
instance by an approved second revision; the previous report remains intact.
The Studio fixtures are fixed, so the Studio comparison uses separate
instances. See `GLSIM-EVIDENCE.json` for the local state transitions.
