Run proof: Savant model subq-savant-1.4, one streaming request, 16 Dec 2026. Target: Euler Vault Kit src, 62 Solidity files, 265823 bytes, 76727 tokens. Usage: prompt 78203 tokens (0 cached), completion 51513 tokens (reasoning 47304), total 129716. Duration: 959 seconds. Terminal recording: demo_terminal_recording.typescript. Reproduce it: export SUBQ_API_KEY and run python3 xray.py on the same repo.

# Repo Xray report

## Entry points

### EVault user operations
* **EVC mediated state changes:** `deposit`, `mint`, `withdraw`, `redeem`, `skim`, `borrow`, `repay`, `repayWithShares`, `pullDebt`, `touch`, `liquidate`, `convertFees`, `transfer`, `transferFrom`, `transferFromMax` are exposed in `EVault.sol`; the EVC routed ones use `callThroughEVC` (`EVault.sol:41-47`, `EVault.sol:86-94`, `EVault.sol:119-129`, `EVault.sol:139`, `EVault.sol:220`; `Dispatch.sol:96-102`). Authentication is `initOperation` → `EVCAuthenticateDeferred` (`Base.sol:81-103`; `EVCClient.sol:41-50`). A controller is required only when the operation is not in `CONTROLLER_NEUTRAL_OPS` (`Base.sol:87`; `Constants.sol:63-64`). Status checks are queued by `EVCRequireStatusChecks` (`EVCClient.sol:88-96`).
* **Direct or EVC authenticated calls:** `approve` (`Token.sol:76-82`), `flashLoan` (`Borrowing.sol:145-158`), `enableBalanceForwarder` / `disableBalanceForwarder` (`BalanceForwarder.sol:26-53`), and `disableController` (`RiskManager.sol:55-61`) use `EVCAuthenticate` (`EVCClient.sol:53-60`). `disableController` also requires stored debt to be zero (`RiskManager.sol:58`).
* **Initialization:** `initialize(address)` is public and one time; the first successful caller on an uninitialized proxy sets `creator` and `governorAdmin` to the supplied address (`Initialize.sol:29-68`; `EVault.sol:20`). `GenericFactory.createProxy` calls it with `msg.sender` as the creator (`GenericFactory.sol:142`).
* **Governance:** `setGovernorAdmin`, `setFeeReceiver`, `setLTV`, `setMaxLiquidationDiscount`, `setLiquidationCoolOffTime`, `setInterestRateModel`, `setHookConfig`, `setConfigFlags`, `setCaps`, and `setInterestFee` are `governorOnly` (`Governance.sol:93-96`, `Governance.sol:256-397`). Through the EVC, operators, non owner sub accounts, and control collateral contexts are rejected (`EVCClient.sol:64-78`). `convertFees` is permissionless but schedules checks via `initOperation` (`Governance.sol:220-253`).
* **EVC only checks:** `checkAccountStatus` and `checkVaultStatus` require `msg.sender == evc` and checks in progress (`RiskManager.sol:69-124`; `EVCClient.sol:23-29`).
* **Views:** permissionless, often routed through `useView` (`EVault.sol:28-38`, `EVault.sol:57-83`, etc.) and `nonReentrantView` (`Base.sol:61-75`).

### Other contracts
* **DToken:** `emitTransfer` is only callable by the parent EVault (`DToken.sol:83-87`); `approve`, `transfer`, and `transferFrom` revert (`DToken.sol:63-77`); views are permissionless.
* **GenericFactory:** `createProxy` is permissionless (`GenericFactory.sol:116-147`). `setImplementation` and `setUpgradeAdmin` are `adminOnly` (`GenericFactory.sol:154-158`, `GenericFactory.sol:167-170`). Getters are views (`GenericFactory.sol:177-207`).
* **ProtocolConfig:** admin functions are `onlyAdmin` (`ProtocolConfig.sol:129-217`); views are permissionless (`ProtocolConfig.sol:94-124`).
* **ESynth:** `setCapacity`, `allocate`, `deallocate`, ignored supply set management, and ownership changes require EVC account owner plus `onlyOwner` (`ESynth.sol:47-50`, `ESynth.sol:109-123`, `ESynth.sol:139-153`, `ESynth.sol:185-192`). `mint` is permissioned by minter capacity (`ESynth.sol:55-75`); `burn` is allowance based (`ESynth.sol:81-103`).
* **EulerSavingsRate:** `deposit`, `mint`, `withdraw`, `redeem`, and `gulp` are permissionless and `nonReentrant` (`EulerSavingsRate.sol:74-108`, `EulerSavingsRate.sol:132-152`). `updateInterestAndReturnESRSlotCache` is permissionless and not locked (`EulerSavingsRate.sol:156-173`).
* **PegStabilityModule:** swap entry points are permissionless (`PegStabilityModule.sol:83-141`); quote functions are views (`PegStabilityModule.sol:146-175`).
* **HookTargetSynth:** `deposit` hook is a view that checks the appended caller against the vault asset (`HookTargetSynth.sol:21-23`, `HookTargetSynth.sol:30-34`); fallback reverts (`HookTargetSynth.sol:26-28`).
* **IRMs:** `IRMLinearKink.computeInterestRate` is only callable by the vault (`IRMLinearKink.sol:30-39`); its view variant is permissionless (`IRMLinearKink.sol:42-49`). `IRMSynth.computeInterestRate` has no caller check (`IRMSynth.sol:70-79`); its view variant is permissionless (`IRMSynth.sol:82-85`).
* **SequenceRegistry:** `reserveSeqId` is permissionless (`SequenceRegistry.sol:25-31`).

## Money paths

* **Deposit/mint:** caller asset → vault via `pullAssets` (`Vault.sol:213`, `AssetTransfers.sol:18-21`); shares → receiver via `increaseBalance` (`Vault.sol:215`, `BalanceUtils.sol:16-38`). **Withdraw/redeem:** shares burned (`Vault.sol:228-229`, `BalanceUtils.sol:40-67`); asset pushed out (`Vault.sol:231`, `AssetTransfers.sol:33-43`). **Skim:** excess asset balance → shares (`Vault.sol:185-203`).
* **Borrow:** debt increased (`Borrowing.sol:73`, `BorrowUtils.sol:44-54`); asset pushed to receiver (`Borrowing.sol:75`, `AssetTransfers.sol:33-43`). **Repay:** asset pulled in (`Borrowing.sol:89`, `AssetTransfers.sol:18-21`); debt decreased (`Borrowing.sol:91`, `BorrowUtils.sol:59-73`). **RepayWithShares:** caller shares burned (`Borrowing.sol:122`, `BalanceUtils.sol:40-67`); receiver debt decreased (`Borrowing.sol:125`, `BorrowUtils.sol:59-73`). **PullDebt:** debt moves from `from` to caller (`Borrowing.sol:139`, `BorrowUtils.sol:75-109`). **FlashLoan:** asset out to caller (`Borrowing.sol:153`), callback (`Borrowing.sol:155`), repayment enforced by balance check (`Borrowing.sol:157`).
* **Liquidation:** debt moves violator → liquidator (`Liquidation.sol:194-196`, `BorrowUtils.sol:75-109`); collateral moves violator → liquidator through EVC `controlCollateral` (`Liquidation.sol:212-218`, `EVCClient.sol:98-103`); remaining debt may be socialized (`Liquidation.sol:222-234`, `BorrowUtils.sol:59-73`).
* **Fees:** interest accrual mints fee shares into `accumulatedFees` (`Cache.sol:98-126`); `convertFees` distributes shares to governor/protocol receivers (`Governance.sol:220-253`, `BalanceUtils.sol:16-38`).
* **DToken:** no value movement; transfers/approvals are disabled (`DToken.sol:57-77`), only transfer events from the EVault (`DToken.sol:83-87`).
* **ESynth:** mint/burn supply (`ESynth.sol:55-103`); `allocate` deposits into a vault and `deallocate` withdraws (`ESynth.sol:109-123`).
* **EulerSavingsRate:** asset deposit/withdraw (`EulerSavingsRate.sol:74-108`, `EulerSavingsRate.sol:118-129`); interest moved through `gulp` / `updateInterestAndReturnESRSlotCache` (`EulerSavingsRate.sol:132-173`).
* **PegStabilityModule:** underlying in → synth minted (`PegStabilityModule.sol:115-141`); synth burned → underlying out (`PegStabilityModule.sol:83-109`).
* **No asset movement:** `ProtocolConfig`, `SequenceRegistry`, `GenericFactory`, and the IRMs move no assets.

## Asymmetries

* **IRM caller authorization:** `IRMLinearKink.computeInterestRate` rejects non vault callers (`IRMLinearKink.sol:30-39`), while `IRMSynth.computeInterestRate` has no caller check and writes `irmStorage` (`IRMSynth.sol:70-79`, especially `IRMSynth.sol:73-75`).
* **Special address validation:** `transferFrom` and `transferFromMax` reject `CHECKACCOUNT_NONE` / `CHECKACCOUNT_CALLER` as `from` (`Token.sol:95-97`), but `withdraw` and `redeem` pass `owner` directly into `initOperation` and later `finalizeWithdraw` (`Vault.sol:153-176`, `Vault.sol:228-229`). `initOperation` resolves `CHECKACCOUNT_CALLER` only for the status check target (`Base.sol:90`), not for the balance/allowance owner.
* **Initialization metadata validation:** `initialize` validates the asset is a contract (`Initialize.sol:37-39`) but does not validate the oracle or unit of account addresses read from the same metadata blob (`ProxyUtils.sol:15-20`).
* **ESynth vault compatibility:** `allocate` checks that the target vault’s EVC matches this contract’s EVC (`ESynth.sol:109-112`), while `deallocate` does not (`ESynth.sol:121-123`).
* **EulerSavingsRate locking:** `gulp` is `nonReentrant` (`EulerSavingsRate.sol:132`), while the parallel interest moving function `updateInterestAndReturnESRSlotCache` is public and unlocked (`EulerSavingsRate.sol:156-173`).

## Absent paths

Within the repository shown:

* **No arbitrary delegatecall target in EVault:** `viewDelegate` is self only (`Dispatch.sol:107-118`), and module addresses are immutables checked at construction (`Dispatch.sol:66-75`).
* **No non governor configuration changes:** all governance setters are guarded by `governorOnly` (`Governance.sol:93-96`, `Governance.sol:256-397`).
* **No non EVC status check call:** `onlyEVCChecks` enforces `msg.sender == evc` and checks in progress (`EVCClient.sol:23-29`, `RiskManager.sol:69-124`).
* **No DToken mint/transfer/approval path:** `approve`, `transfer`, and `transferFrom` revert (`DToken.sol:63-77`); only the EVault may emit transfer events (`DToken.sol:83-87`).
* **No flash loan asset drain without repayment:** post callback balance must be at least the original balance (`Borrowing.sol:157`).
* **No self liquidation, unrecognized collateral liquidation, disabled collateral liquidation, deferred violator liquidation, or cool off bypass in the liquidation entry point:** each is explicitly checked (`Liquidation.sol:86`, `Liquidation.sol:88`, `Liquidation.sol:92`, `Liquidation.sol:95`, `Liquidation.sol:98`).
* **No withdraw/redeem beyond vault cash:** `vaultCache.cash < assets` reverts (`Vault.sol:226`).
* **No fee withdrawal function in PegStabilityModule:** only swaps and quotes exist (`PegStabilityModule.sol:83-175`).
* **No ESynth capacity change except by owner:** `setCapacity` is `onlyEVCAccountOwner onlyOwner` (`ESynth.sol:47-50`).
* **No ProtocolConfig admin change except by admin:** all mutators are `onlyAdmin` (`ProtocolConfig.sol:129-217`).
* **No shared storage path from direct module calls into an EVault:** EVault routes to modules by delegatecall (`Dispatch.sol:121-129`); deployable modules are separate contracts (e.g., `Borrowing.sol:167-169`).

## Ranked findings

### 1. Zero repay liquidation can seize collateral and socialize debt
**Severity: High/Critical.**
`calculateMaxLiquidation` computes `maxRepayValue` and then `liqCache.repay` by integer division (`Liquidation.sol:174-180`). If `maxRepayValue * liability < liabilityValue`, `repay` truncates to zero while `yieldBalance` remains positive (`Liquidation.sol:179-180`). `executeLiquidation` transfers debt only when `repay > 0` (`Liquidation.sol:194-196`), but transfers collateral whenever `yieldBalance > 0` (`Liquidation.sol:212-218`), gated only by the caller supplied `minYieldBalance` (`Liquidation.sol:190`). If the seized collateral exhausts the violator’s collateral, the remaining debt can then be socialized (`Liquidation.sol:222-234`).

**PoC sketch:** create a violator with a tiny debt in a high value asset and collateral worth slightly less than the liability value. Call `liquidate(violator, collateral, type(uint256).max, 0)`. With `liability == 1`, any branch where `collateralValue < maxYieldValue` yields `maxRepayValue * 1 / liabilityValue == 0` while `yieldBalance > 0`. The liquidator receives collateral for zero repayment, and the debt is written off if socialization is enabled.

**Evidence to confirm:** a fork test asserting `Liquidate.repayAssets == 0 && Liquidate.yieldBalance > 0`, violator collateral balance drops to zero, violator debt is reduced/socialized, and liquidator collateral balance increases. Also assert `maxRepayValue * liqCache.liability.toUint() < liqCache.liabilityValue` at `Liquidation.sol:179`.

### 2. IRMSynth interest rate can be mutated by anyone
**Severity: Medium/Low.**
`IRMLinearKink.computeInterestRate` enforces `msg.sender == vault` (`IRMLinearKink.sol:30-39`), but `IRMSynth.computeInterestRate` has no such check and writes `irmStorage` (`IRMSynth.sol:70-79`, especially `IRMSynth.sol:73-75`). The rate adjustment is bounded and time gated (`IRMSynth.sol:17-21`, `IRMSynth.sol:92-113`), but an arbitrary caller can choose when to trigger the update.

**PoC sketch:** after `ADJUST_INTERVAL`, call `IRMSynth.computeInterestRate(address(0), 0, 0)` from an arbitrary address. The stored `lastRate` updates based on the oracle quote. An attacker can time this around oracle movements to push rates up or down within the 10% adjustment and min/max bounds.

**Evidence to confirm:** a test showing a non vault caller succeeds and emits `InterestUpdated`, while the same call to `IRMLinearKink.computeInterestRate` reverts with `E_IRMUpdateUnauthorized`.

### 3. Withdraw/redeem do not validate special owner addresses
**Severity: Low.**
`transferFrom` and `transferFromMax` reject `CHECKACCOUNT_NONE` / `CHECKACCOUNT_CALLER` as `from` (`Token.sol:95-97`). `withdraw` and `redeem` do not; they pass `owner` to `initOperation` (`Vault.sol:154`, `Vault.sol:168`) and later use the original `owner` for allowance and balance changes (`Vault.sol:228-229`, `BalanceUtils.sol:114-126`, `BalanceUtils.sol:40-67`). `initOperation` resolves `CHECKACCOUNT_CALLER` only for the status check target (`Base.sol:90`).

**Impact:** shares held at `address(1)` cannot be withdrawn/redeemed by a normal caller; the call schedules a check on the caller but attempts to burn `address(1)`’s shares. It is primarily a stuck funds/confusing input issue, not a theft primitive.

**Evidence to confirm:** a test with shares at `address(1)`; `redeem(max, receiver, address(1))` reverts on allowance/balance while the scheduled status check was for the caller.

### 4. Initialization does not validate oracle or unit of account metadata
**Severity: Low/configuration risk.**
`initialize` checks only that the asset has code (`Initialize.sol:37-39`), while asset, oracle, and unit of account all come from trailing metadata (`ProxyUtils.sol:15-20`). A permissionless factory caller (`GenericFactory.sol:116-147`) can create a vault with a zero or arbitrary oracle. Zero oracle makes liquidity functions revert with `E_NoPriceOracle` (`LiquidityUtils.sol:122-124`); an arbitrary oracle can misprice collateral. This does not break an existing correct vault, but it enables misleading or broken vault deployments.

**Evidence to confirm:** deploy a proxy with metadata containing `oracle == address(0)`; `initialize` succeeds, while `accountLiquidity` / `checkAccountStatus` revert with `E_NoPriceOracle`.
