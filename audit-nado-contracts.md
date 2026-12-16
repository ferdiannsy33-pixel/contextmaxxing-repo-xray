Run proof: Savant model subq-savant-1.4, one streaming request, 16 Dec 2026. Target: Nado Protocol core/contracts, 52 Solidity files, 336259 bytes, 100014 tokens. Usage: prompt 103001 tokens (102912 cached), completion 53946 tokens (reasoning 47837), total 156947. Duration: 784 seconds. Terminal recording: demo_terminal_recording.typescript. Reproduce it: export SUBQ_API_KEY and run python3 xray.py on the same repo.

# Repo Xray report

# Security audit

Scope: the Solidity source in this repository as provided. Every claim cites `File.sol:line`. OpenZeppelin dependencies are imported but not included in the repo, so absence claims below are statements about the files shown, not about the OZ library.

---

## 1. Entry points (authentication / authorization map)

**Endpoint.sol** (the front door)
| Function | Who can call | Cite |
|---|---|---|
| `initialize` | deployer only (`onlyImplDeployer`) | Endpoint.sol:45-80 |
| `depositCollateral(bytes12,...)` | anyone | Endpoint.sol:124-142 |
| `depositCollateralWithReferral` | anyone (sanctions checked) | Endpoint.sol:144-188, checks :155-156 |
| `submitSlowModeTransaction` | anyone (delegatecall to EndpointTx) | Endpoint.sol:194-204 |
| `executeSlowModeTransaction` | anyone, only after `executableAt` | Endpoint.sol:255-260, :217-219 |
| `processSlowModeTransaction` | `onlySelf` | Endpoint.sol:262-273, :84-87 |
| `addOrderSigner` / `deleteOrderSigner` / `addNlpPool` / `updateNlpPool` / `deleteNlpPool` | `onlySelf` | Endpoint.sol:309, 327, 342, 368, 376 |
| `submitTransactionsChecked` | `msg.sender == sequencer` + quorum signature | Endpoint.sol:415-451, :423, :444 |
| `submitTransactionsCheckedWithGasLimit` | **anyone** (no sequencer check, no signature) | Endpoint.sol:459-502 |
| `setInitialPrice` | spot/perp engine only, price must be unset | Endpoint.sol:504-514 |
| `upgradeEndpointTx` | ProxyManagerHelper only | Endpoint.sol:558-565 |

**Clearinghouse.sol**: all balance moving functions are `onlyEndpoint` (EndpointGated.sol:27-37): `depositCollateral` :200, `transferQuote` :218, `depositInsurance` :259, `withdrawInsurance` :276, `delistProduct` :301, `rebalanceXWithdraw` :334, `updateFeeTier` :352, `updatePrice` :365, `withdrawCollateral` :398, `mintNlp` :460, `burnNlp` :492, `forceRebalanceNlpPool` :539, `nlpProfitShare` :558, `claimSequencerFees` :576, `settlePnl` :633, `liquidateSubaccount` :648, `deleverage` :663, `clearNlpPoolPosition` :785.
Other: `initialize` deployer only :32-47; `registerProduct` engine only :148-157; `addEngine` owner :163-188; `upgradeClearinghouseLiq` helper only :691-698; `setWithdrawPool`/`setSpreads` owner :764, :769; `checkMinDeposit` anyone :712-729; `assertCode`/`manualAssert` view :731, :748.

**ClearinghouseLiq.sol**
* `liquidateSubaccountImpl` (ClearinghouseLiq.sol:614) and `deleverageImpl` (ClearinghouseLiq.sol:665) have **no access modifier**. They are intended to run only via `delegatecall` from Clearinghouse (Clearinghouse.sol:657-661, :672-676).

**OffchainExchange.sol**
* `matchOrders` endpoint :653; `updateMarket` engine :270-283; `updateFeeTier` clearinghouse :974-982; `updateBuilder` endpoint :408; `updateTierFeeRates` endpoint :984; `dumpFees` endpoint :915; `claimBuilderFee` endpoint :893; `tryCloseIsolatedSubaccount` endpoint or clearinghouse :153-159; `createIsolatedSubaccount` endpoint :1021; `assertProduct` **unrestricted** but read only :1177-1247.

**BaseWithdrawPool / WithdrawPool.sol**
* `submitFastWithdrawal` anyone, gated by platform signature set :100-134 (verification :109-110).
* `submitWithdrawal` clearinghouse only :136-162 (:142).
* `removeLiquidity` owner :181-187.
* `initialize` deployer :WithdrawPool.sol:16-21.

**ContractOwner / ContractOwnerExt**
* `initialize` deployer :54-77; `setFeeCollector` owner :79; `upgradeContractOwnerExt` helper :99-106; `submit*` deployer :128, :154; `addOrUpdateProducts`, `updateVenue`, `addEngine`, `assign*`, `setWithdrawPool`, `setSpreads`, `removeWithdrawPoolLiquidity` owner :184, :263, :278, :286, :294, :298, :302, :306, :310; `createDirectDepositV1` **anyone** :321; `creditDepositV1` **anyone** :337; `wrapVaultAsset` **anyone** :345; `replaceUsdcEWithUsdc` anyone on chain 57073 :443; `withdrawFromDirectDepositV1` owner :457.
* ContractOwnerExt: owner/onlyDeployer gates at :13, :27, :43, :73, :87, :103, :115, :131, :155, :191, :207.
* `fallback()` delegatecalls `contractOwnerExt` with no gate of its own (ContractOwner.sol:36-52); each delegate function is individually gated.

**Engines**
* `updateBalance`, `settlePnl`, `updateQuoteFromInsurance` are `_assertInternal` (BaseEngine.sol:199-201; SpotEngine.sol:104, :184, :213; PerpEngine.sol:68, :82), callable only by whitelisted endpoint/clearinghouse/offchain exchange (BaseEngine.sol:215-217).
* `socializeSubaccount` clearinghouse only: SpotEngine.sol:245, PerpEngine.sol:146.
* `updateStates` endpoint only: SpotEngineState.sol:265; PerpEngineState.sol:103-105.
* `addOrUpdateProduct` owner: SpotEngine.sol:76; PerpEngine.sol:39.
* `getRisk`, `getPositionPnl`, `getSettlementState`, `tryUnlockNlpBalance`, `manualAssert`, `assertUtilization` are unpermissioned reads (BaseEngine.sol:62-67; SpotEngine.sol:233, :285; PerpEngine.sol:117, :126, :187).

**ProxyManager / Verifier / Airdrop / DirectDepositV1**
* ProxyManager: `initialize` deployer BaseProxyManager.sol:129; `submitImpl`/`refreshCodeHash` submitter :ProxyManager.sol:16-44; `registerRegularProxy`, `migrateAll`, `bootstrap*`, `updateSubmitter`, `forceMigrateSelf` owner BaseProxyManager.sol:46, :254, :155, :182, :246, :250.
* Verifier: `initialize` deployer :56-68; `initializeV2` anyone but requires owner set :76-79; `assignPubKey`/`assignEcdsaSigner`/`deletePubkey` owner :92, :116, :127; signature helpers public :187, :295, :308, :330, :355, :370, :385.
* Airdrop: `registerMerkleRoot` owner Airdrop.sol:30-37; `claim` anyone :72-80.
* DirectDepositV1: `creditDeposit` anyone :83; `withdraw`/`withdrawNative` owner :103, :108; `receive` anyone :64.

---

## 2. Money / token paths (entry → exit)

**A. Deposit**
1. Endpoint.sol:144-188 → `handleDepositTransfer` (EndpointStorage.sol:114-122: `transferFrom(user → clearinghouse)`) → queue entry (Endpoint.sol:171-187).
2. Execution: Endpoint.sol:255 → :262 → EndpointTx.sol:319-326 → `validateSender` (EndpointTx.sol:18-24) → Clearinghouse.sol:200-216 → `SpotEngine.updateBalance` (SpotEngine.sol:208-226).

**B. Withdraw (slow/sequencer)**
EndpointTx.sol:599-622 (V1) / :623-651 (V2) → `validateSignedTx` (:196-238) → `chargeFee` (:244-251) → Clearinghouse.sol:398-428 → `handleWithdrawTransfer` (Clearinghouse.sol:384-392: token → withdraw pool, then `submitWithdrawal`) → BaseWithdrawPool.sol:136-162 (token → user). Health check at Clearinghouse.sol:422-426; utilization at :420.

**C. Fast withdraw**
BaseWithdrawPool.sol:100-134 → `Verifier.requireValidTxSignatures` (:330-353) → `resolveFastWithdrawal` (:56-98) → fee (:122-131) → `handleWithdrawTransfer` (:214-220: pool → user).

**D. Matching / fees**
Endpoint.sol:415-451 → :397-413 → EndpointTx.sol:685-710 → OffchainExchange.sol:653-868 → `applyFee` (:520-587) → `_updateBalances` (:211-242) → engine `updateBalance`. Fees land in `market.collectedFees` (:820-833) and `collectedBuilderFee` (:577-586).

**E. Fee consolidation**
`dumpFees` OffchainExchange.sol:915-953 (collected fees → X_ACCOUNT) and `claimSequencerFees` Clearinghouse.sol:576-619 (`sequencerFee` + FEES_ACCOUNT balances → X_ACCOUNT), invoked from EndpointTx.sol:356-380.

**F. Liquidation**
EndpointTx.sol:571-592 → Clearinghouse.sol:648-661 (delegatecall) → ClearinghouseLiq.sol:614-663 → `_handleLiquidationPayment` :452-612 (engine balances, insurance :507/:544/:584) and `_finalizeSubaccount` :279-418 (insurance and socialization :391-416).

**G. Insurance**
Deposit: EndpointTx.sol:503-512 → Clearinghouse.sol:259-274. Withdraw: owner queued EndpointTx.sol:513-526 → Clearinghouse.sol:276-299 → withdraw pool.

**H. NLP**
Mint/burn Clearinghouse.sol:460-537 (quote ↔ NLP, pool rebalance :446-458); force rebalance :539-556; profit share :558-574; pool deletion sweep :785-829.

**I. Airdrop**
Airdrop.sol:72-80 → `_verifyProof` :39-60 (claimed set at :59) → `safeTransfer` :68.

**J. Direct deposit**
ContractOwner.sol:321-335 (DDA creation) → DirectDepositV1.sol:83-101 → Endpoint.sol:144-188 → path A.

**K. Withdraw pool liquidity**
BaseWithdrawPool.sol:181-187 (owner only).

---

## 3. Asymmetries (check present on one path, missing on a parallel path)

**A1. Spread health uses long weights for short legs.**
`BaseEngine.getCoreRisk` calls `RiskHelper._getWeightX18(risk, 1, healthType)` (BaseEngine.sol:190) regardless of the sign of the balance, while `_calculateProductHealth` uses the actual amount (BaseEngine.sol:167). Consumers: `RiskHelper._getSpreadWeightX18` (RiskHelper.sol:66-70) and `Clearinghouse.getHealth` (`existingWeight` Clearinghouse.sol:132-133, `spreadWeight` :134-138, application :140-142). Because `_addOrUpdateProduct` enforces `shortWeight ≥ 1 ≥ longWeight` (BaseEngine.sol:235-241), short legs inside spreads are evaluated with the *lower* long weight, overstating health.

**A2. `createIsolatedSubaccount` moves quote with no health check.**
OffchainExchange.sol:1096-1109 moves margin parent → isolated; nothing checks the parent afterwards. The parallel quote moving path `transferQuote` does check health after moving (Clearinghouse.sol:254-256), as does `venueTransferBalance` (EndpointTx.sol:90-106).

**A3. NLP mint/burn economics are not covered by the user signature.**
`Verifier.computeDigest` for MintNlp/BurnNlp hashes only sender, amount, nonce (Verifier.sol:437-462), but `EndpointTx` passes `oraclePriceX18` and `nlpPoolRebalanceX18` (EndpointTx.sol:724-729, :744-749) and Clearinghouse uses them to set the NLP price, the mint/burn amount and the pool allocation (Clearinghouse.sol:469-484, :500-524). Same pattern for `feeX18`: it is not in the TransferQuoteV2 digest (Verifier.sol:476-489) but is charged (EndpointTx.sol:806-807); likewise VenueDeposit/VenueTransfer digests (Verifier.sol:504-537) omit `feeX18` charged at EndpointTx.sol:130 and :180.

**A4. `ClearinghouseLiq` implementation functions are unguarded.**
ClearinghouseLiq.sol:614 and :665 have no `onlyEndpoint`, unlike every Clearinghouse endpoint function (Clearinghouse.sol:648-676 are onlyEndpoint). Today a direct call reverts because the proxy's storage has no clearinghouse/engines (`getHealthFromClearinghouse` at ClearinghouseLiq.sol:26-31 calls address(0), which fails the extcodesize check; `deleverageImpl` :668-674 reads zero engines). The guard is absent, not present.

**A5. Gas probe lacks the sequencer gate.**
`submitTransactionsChecked` requires `msg.sender == sequencer` (Endpoint.sol:423); `submitTransactionsCheckedWithGasLimit` does not (Endpoint.sol:459-463) yet runs the same `processTransaction` (:487-490). It cannot persist state: both exits are `verifier.revertGasInfo` (Endpoint.sol:494-496, :498-501; Verifier.sol:81-90 always reverts).

**A6. Withdraw pool index monotonicity is enforced by the caller, not the pool.**
`submitWithdrawal` assigns `minIdx = idx` with no `idx > minIdx` check (BaseWithdrawPool.sol:149), while the fast path enforces `idx > minIdx` (:106). Monotonicity currently holds only because the clearinghouse always passes `nSubmissions` (Clearinghouse.sol:391, :298, EndpointTx.sol:338, :621, :650, Clearinghouse.sol:348), which increases (Endpoint.sol:258, :449).

**A7. `sendTo == token` is handled oppositely on the two withdrawal paths.**
Slow path marks the index and returns without transfer (BaseWithdrawPool.sol:151-153); fast path transfers to `sendTo` (BaseWithdrawPool.sol:133 → :219).

**A8. Sanctions checks exist on deposit but not on exits.**
Deposit checks both parties (Endpoint.sol:155-156) and Airdrop checks (Airdrop.sol:50-53); withdrawals (Clearinghouse.sol:398-428, BaseWithdrawPool.sol:100-162) check nothing. This may be intentional (allow exits) but is an asymmetry.

**A9. VenueDeposit skips the sanctions check** that the ordinary deposit path performs (EndpointTx.sol:120-122 documents this as intentional).

---

## 4. Dangerous paths that do NOT exist anywhere in the repo

Because the whole repo was provided, I can state these absences:

* **No engine balance mutation from an arbitrary caller.** `SpotEngine.updateBalance` (SpotEngine.sol:177-226) and `PerpEngine.updateBalance` (PerpEngine.sol:61-76) both call `_assertInternal` (BaseEngine.sol:199-201), and `canApplyDeltas` is only set in `_initialize` for the endpoint, clearinghouse and offchain exchange (BaseEngine.sol:215-217).
* **No clearinghouse fund movement without `onlyEndpoint`.** Every function that touches tokens or engine balances is gated (list in §1); the only ungated ones are views or the delegatecall wrappers (Clearinghouse.sol:648, :663).
* **No persistent state change from `submitTransactionsCheckedWithGasLimit`.** The function has no return path that does not revert (Endpoint.sol:494-496, :498-501; Verifier.sol:81-90).
* **No airdrop double claim / reentrancy:** `claimed` is written before the transfer (Airdrop.sol:59 vs :68) and `claimed[week][sender] == 0` is required (:45).
* **No withdraw pool replay:** `markedIdxs` is set before any external call (BaseWithdrawPool.sol:105-107, :144-147), and the fast path verifies signatures over `(tx, idx)` (Verifier.sol:308-325).
* **No `delegatecall` to a caller supplied target.** Delegatecalls are only to `endpointTx` (Endpoint.sol:94), `clearinghouseLiq` (Clearinghouse.sol:657, :672), `contractOwnerExt` (ContractOwner.sol:42); each target is set through ProxyManagerHelper (Clearinghouse.sol:691-698, Endpoint.sol:558-565, ContractOwner.sol:99-106).
* **No `selfdestruct`, no `tx.origin` authorization** other than the deliberate deployer guard (DeployerGuard.sol:50).
* **No arbitrary token approval:** approvals are bounded (ContractOwnerExt.sol:32, ContractOwner.sol:365-367, DirectDepositV1.sol:92).
* **No direct withdrawal from isolated subaccounts:** `withdrawCollateral` rejects them (Clearinghouse.sol:405).

Caveat: functions in imported OpenZeppelin code (`Initializable`, `OwnableUpgradeable`, `ECDSA`, `MerkleProof`, `SafeERC20`) are not part of this repo and are assumed standard.

---

## 5. Ranked findings

### 1. Spread health evaluated with the wrong (long) weight for short legs: Medium
* Evidence: BaseEngine.sol:190 passes `1` as the amount; RiskHelper.sol:44-52 therefore always picks the long weight. Used at RiskHelper.sol:66-70 and Clearinghouse.sol:132-142, while the main contribution path uses the true sign (BaseEngine.sol:167).
* PoC sketch: list a spread pair with `shortWeightMaintenance = 1.2e9`, `longWeightMaintenance = 1.0e9`; open spot short 100 and perp long 100; call `getHealth(sub, MAINTENANCE)`. Compare with the same computation substituting the short weight. The returned health is systematically higher, i.e. margin is overstated.
* Confirming evidence: a unit test with asymmetric weights, or an invariant test that health is invariant under swapping long/short weights when positions are short.

### 2. Unsigned economic fields (NLP price/allocation, V2 fees): Medium
* Evidence: Verifier.sol:437-462 vs EndpointTx.sol:724-729, :744-749 and Clearinghouse.sol:469-484, :500-524; fee fields Verifier.sol:476-489, :504-537 vs EndpointTx.sol:806-807, :130, :180.
* PoC sketch: take a user signed `SignedMintNlp` with `oraclePriceX18 = 1e18`; recompute the digest with `oraclePriceX18 = 10e18`; it is unchanged; submit through the sequencer path (Endpoint.sol:415-451). The user receives 1/10 of the NLP and the pools receive the quote according to the submitter's array.
* Confirming evidence: a test showing `verifier.computeDigest` is identical for two different `oraclePriceX18` values. Impact is bounded by the signer quorum being the submitter.

### 3. Isolated margin transfer without parent health check: Medium Low
* Evidence: OffchainExchange.sol:1096-1109 vs Clearinghouse.sol:254-256.
* PoC sketch: parent with zero quote balance creates an isolated subaccount with `margin = 100e18` via a signed isolated order; the parent's quote balance becomes `-100e18` while the isolated account holds `+100e18` and can trade.
* Confirming evidence: a test asserting `getHealth(parent, INITIAL) < 0` immediately after `createIsolatedSubaccount` succeeds.

### 4. `_tryCloseIsolatedSubaccount` trusts a zero parent and can redirect funds to FEES_ACCOUNT: Low Medium
* Evidence: `isIsolatedSubaccount` is a pure suffix check on user chosen name bytes (RiskHelper.sol:83-89); `_tryCloseIsolatedSubaccount` reads `parentSubaccounts[subaccount]` (OffchainExchange.sol:173) and credits it for perp vQuote and spot quote (:174-202) with no zero check.
* PoC sketch: create a subaccount whose 12-byte name ends in the magic 3 bytes; get it liquidated to finalization (ClearinghouseLiq.sol:636-642 calls `tryCloseIsolatedSubaccount`); its remaining quote is credited to `FEES_ACCOUNT` instead of being handled normally.
* Confirming evidence: a test with a crafted subaccount name showing the FEES_ACCOUNT balance increases.

### 5. Socialization divisions can revert, blocking finalization: Low Medium (reachability unproven)
* Evidence: `PerpEngine.sol:173-175` divides by `state.openInterest`; `SpotEngine.sol:261-264` divides by `totalDepositsNormalized` and requires a positive multiplier.
* PoC sketch: construct a liquidatee with `amount == 0` and negative `vQuoteBalance` on a product whose `openInterest == 0`; finalization reaches PerpEngine.sol:173 and reverts with `DBZ`. Similarly, bad debt exceeding deposits makes SpotEngine.sol:264 revert.
* Confirming evidence: a unit test that builds the state directly and calls `_finalizeSubaccount`; I could not prove from the repo alone that the state is reachable in production.

### 6. `ClearinghouseLiq` entry points lack `onlyEndpoint`: Low (defense in depth)
* Evidence: ClearinghouseLiq.sol:614, :665.
* PoC sketch: call `liquidateSubaccountImpl` directly on the ClearinghouseLiq proxy. It reverts today because `clearinghouse` is zero in the proxy's storage (ClearinghouseLiq.sol:30) and the call to address(0) fails the extcodesize check.
* Confirming evidence: a direct call test showing the revert, plus the observation that any future storage initialization of that proxy would turn this into a real path.

### 7. Gas probe lacks the sequencer gate: Low (not exploitable for state)
* Evidence: Endpoint.sol:459-463 vs :423. Every exit reverts (Endpoint.sol:494-496, :498-501; Verifier.sol:81-90).
* PoC sketch: a non sequencer calls it with a valid batch; the call executes transactions and then reverts with `G <i> <gas>`, leaving no state.
* Confirming evidence: a test asserting the revert and unchanged balances. The risk is a future refactor that removes the terminal revert.

### 8. Withdraw pool index monotonicity not self enforced; `sendTo == token` strands funds: Low
* Evidence: BaseWithdrawPool.sol:149 (no check), :151-153 (skip) vs :106 and :133.
* PoC sketch: submit a V2 withdrawal with `sendTo = token`; `markedIdxs[idx]` becomes true and the clearinghouse's tokens stay in the pool; no retry is possible.
* Confirming evidence: a test showing the pool balance increases and the user's balance is debited with no user transfer.

### 9. Airdrop leaf is double hashed: Low (consistency)
* Evidence: Airdrop.sol:54-57 hashes `abi.encode(sender, amount)` and then hashes the 32-byte result again. It is secure if the tree generator does the same; otherwise every claim fails (griefing, no theft).
* Confirming evidence: comparing with the off chain tree builder, or a test proving a standard single hash leaf.

### 10. `replaceUsdcEWithUsdc` is permissionless at par: Low
* Evidence: ContractOwner.sol:443-455. Any holder of USDC can take a DDA's entire USDC.e balance at 1:1.
* PoC sketch: on chain 57073, with a DDA holding USDC.e, call it with USDC approved; receive all the USDC.e. Profitable only if USDC.e trades below USDC.
* Confirming evidence: a fork test with a depegged USDC.e.

### 11. No self match prevention: Low
* Evidence: OffchainExchange.sol:653-868 never compares taker and maker senders; fees/rebates are applied to both (OffchainExchange.sol:520-587) and the post trade health hook is a deliberate no op (:641-651).
* PoC sketch: if a negative maker rate is configured, submit a buy and a sell from the same account at the same price; the maker rebate exceeds the taker fee when the rates cross, and `collectedFees` (OffchainExchange.sol:820-833) goes negative.
* Confirming evidence: a test with a negative maker tier showing a positive net quote change for the self match.

---

### Notes on paths I checked and found consistent
* `transferQuote` enforces same address subaccounts and isolated account direction rules (Clearinghouse.sol:229-252).
* Liquidation amount checks and the post liquidation health requirements are applied on both spot/spread/perp branches (ClearinghouseLiq.sol:65-194, :577-582).
* Fast withdrawal replay is blocked by `markedIdxs` set before the external calls (BaseWithdrawPool.sol:105-110).
* The slow mode queue consumes entries only after the gas reservation check (Endpoint.sol:217-251), and the reserved budget design prevents caller induced out of gas skips.
