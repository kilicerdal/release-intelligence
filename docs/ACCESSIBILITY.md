# Accessibility review

## 15.0 evidence links and rapid navigation

The [view inventory](VERIFICATION11.md#browser-coverage-and-retained-reports) includes the five [evidence views](WORKSHOP144.md#follow-a-decision-to-its-evidence) in both editions. Testing both themes at two dashboard widths and three offline widths covers 127 × 4 = 508 dashboard combinations and 49 × 6 = 294 offline combinations. The [browser tests](../e2e/continuity150.spec.ts) exercise every answer and report link with tab storage blocked. They check focus, the browser Back action, the return link, source pointers and the printed references.

The offline Java and test explorer views now replace the main landmark when the address changes. The destination takes focus as it opens, with the heading as its accessible name. You can wait for that name, then use **H** to move to the next heading.

I ran the saved HTML in Firefox ESR 153.9.0 with Orca 43.1 and Speech Dispatcher 0.11.4 on an isolated Debian virtual display. The browsers had no network access or shared host folders. I inspected the text Orca sent to the speech service. This checks announcements in one browser and reader pairing. It cannot measure pronunciation, listening comfort or how much speech a listener would hear before the next key interrupts it.

| Exercise                    | Observed result                                                                                                                                                                                                                                                                                            |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Rapid return under load     | All five runs announced the Java hold result, the explorer title on entry and after Back, the selected February 29 test and both updated counts. None reported “No more headings”. On return the title was spoken as **main content**. **H** moved to **On-time return marked late**, a level-two heading. |
| Compare the rebate builds   | Each change announced the selected stage, passing count, release check, exit code and reason. The two blocking reasons were a missing test and a failed test. The repaired build announced **Review**, exit 3.                                                                                             |
| Complete the review         | Orca read each transaction event once, the final score and all five evidence links. The reset prompt announced **Keep my review** and the warning once. Escape preserved the review and reload restored the score.                                                                                         |
| Compare two refund outcomes | The reader identified the blocked writer and rollback, the circular wait and the recorded abort with SQLSTATE 40P01. Both comparison tables announced their first column headers.                                                                                                                          |
| Print the report            | The Firefox dialog announced one sheet and offered Save to PDF. Chromium produced one page on both A4 and US Letter with a 400-character note and half-inch margins. Browser settings can change pagination.                                                                                               |

For the rapid exercise, I ran one extra CPU worker in a four-core guest for each pass. The keyboard driver used a 260 ms delay within groups of commands, with one or two seconds between groups. Each pass opened the Java case, chose **Hold for a test**, selected all six tests in the explorer, inspected the failing build and used **Alt+Left** followed by **H**. Toggling the due-day test twice announced one then two detected defects and five then six selected tests.

**One heading limitation remains.** In a separate paced walkthrough, changing the address from `#rebate-regression` to `#ai-challenge` announced the new title, but **H** reported “No more headings”. **Tab** still reached **Hold** and Orca announced the $2.24 result. On repeat, **Ctrl+Home** followed by three presses of **H** read the title, inputs and decision in order. This worked both after the same address change and on a fresh load. Raw speech transcripts remain local.

## 14.4 workshop and architecture

The [view inventory](VERIFICATION11.md#browser-coverage-and-retained-reports) has 122 dashboard destinations at two widths and 44 offline destinations at three widths. Two themes yield 488 dashboard combinations and 264 offline combinations. The new destinations cover architecture in both editions and evidence integrity in the dashboard. The [keyboard tests](../e2e/continuity144.spec.ts) exercise search, confirmation, persistence and in-memory fallback. The [architecture tests](../e2e/architecture144.spec.ts) follow each build into the corresponding evidence at 320 pixels.

The [print exercise](WORKSHOP144.md#keep-the-report) was checked in Chromium on US Letter and A4. A separate US Letter check included a 400-character note. Browser margin, font and scale preferences may change pagination.

On the final offline file I repeated keyboard exercises in the isolated Firefox and Orca setup below. The reset dialog announced **Keep my review** and the warning about losing answers, corrections and notes once. Escape kept the draft. Orca announced five supported decisions before and after reload, and the Firefox print dialog reported one sheet and offered Save to PDF. The paced walkthrough also announced both refund scenarios, the Java result and the heading on return to the explorer.

Rapid navigation had a timing limitation. At 260 ms between keys, pressing **H** immediately after a view change sometimes reported no more headings. During simultaneous tests, a return to the explorer announced only the heading level. After that load ended the return announced the title too. Pause for the new view to appear before using heading navigation. These checks used text sent to the speech service, without a human listening assessment.

## 14.0 workshop and refund exercises

I tested the [single HTML file](../demo/interactive/index.html) in Firefox ESR 153.9.0 with Orca 43.1 and Speech Dispatcher 0.11.4 on Debian. The browser ran on a virtual display with no external network. Keyboard automation sent the keystrokes. I checked the text Orca sent to the speech service. This measures what the reader announced in these tasks. It cannot assess pronunciation, listening comfort or compatibility with other reader and browser combinations.

| Task                       | What to do                                                                                                                    | Result                                                                                                                                               |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Block a refund             | Open **Race the refunds**, use Tab to reach **Next step**, press Space three times and choose **Roll back instead**.          | One sentence group per transition. The reader identifies the blocked Portal and Wallet’s rollback. It announces the comparison and the table header. |
| Inspect a deadlock         | Select **Deadlock + retry**, advance to the circular wait and compare with the saved result. Use T to reach the tables.       | Orca identifies both writers, the recorded Wallet abort with SQLSTATE 40P01 and the journal header. A live run may abort either writer.              |
| Complete a release review  | Select **Take the five-minute challenge**, use Tab and Space to choose answers and advance the transactions. Open the report. | Each advance gives an event number and action. The fourth event describes the newly focused question. The report announces the final score.          |
| Return to a test selection | Select all tests in **Test effectiveness explorer**, inspect the failure, then go Back.                                       | Orca identifies the selected toggle and reads complete detection and selection counts after changes.                                                 |

The first refund replay repeated the entire timeline and SQL. A dedicated status message now announces the current step once. In the practice review Orca initially spoke isolated numbers and ran option letters into the answer text. The revised controls keep the visible letters decorative and expose full event descriptions. [Refund tests](../e2e/race14.spec.ts) and [workshop tests](../e2e/workshop14.spec.ts) check the corresponding controls, focus and accessible names.

In one run under load, speech after Back omitted the heading. The selected controls and live counts remained available. A separate run with 260 ms key delays included the heading. Allow the page to settle before using H again. The exercise does not guarantee identical announcement timing.

The [automated inventory](VERIFICATION11.md#browser-coverage-and-retained-reports) covers 120 dashboard destinations at two widths and 43 offline destinations at three widths. Checking both themes gives 480 dashboard combinations and 258 offline combinations.

## 13.4 keyboard and screen-reader review

I opened the single-file tour in Firefox ESR 153.9.0 with Orca 43.1 in a disposable Debian environment. Firefox ran on a virtual display with network access disabled. I sent keyboard input to the browser and checked the text Orca sent to its speech service. No listener assessed pronunciation or timing. This exercise covers selected tasks in one browser and screen-reader pairing.

| Task                        | Keys and action                                                                                                                                               | Observed announcement                                                                                                           |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Hold a Java change          | Use H to find the opening heading, Tab to the Java link, then use the heading and Tab to reach **Hold for a test**. Press Enter and move to the next heading. | “You held the defect.”                                                                                                          |
| Inspect the mutation        | Follow **Trace all five builds**, Tab to **How strong is this test?** and expand it. Tab to **Assertion present** and press Space.                            | The control changed from collapsed to expanded. Orca announced “Mutation detected” and the expected and observed values.        |
| Read the evidence           | Use H for the next heading and T for the next table. Repeat for the rebate build.                                                                             | Orca read the mutation result and identified the table header, the 1,098 and 10,001 input headings and the rounding comparison. |
| Return from a failing build | Choose **Test explorer**, then **Select all**. Follow **Inspect the failing build**, use Alt+Left and Tab to the February 29 check. Toggle it twice.          | The check was still pressed. Orca reported one detected defect and five selected tests, then two detected and six selected.     |
| Check the AI example        | Open **AI vs. rules**, Tab to **Hold**, press Space and move to the result heading.                                                                           | Orca identified the independent calculation and read “$2.24 · Hold matches your call.”                                          |

The first pass joined adjacent counts in the live announcement. A dedicated sentence now separates detections, escapes and selections. The [browser test](../e2e/portable13.spec.ts) checks the message for every subset of the six assertions. Both repair views in the dashboard and the portable tour also expand the test-strength comparison during automated accessibility checks. Raw speech logs remain local.

## 13.0 local review

The [view inventory](VERIFICATION11.md#browser-coverage-and-retained-reports) now includes all ten Java stages. The dashboard had 113 destinations at two widths in both themes. The portable tour had 36 views at three widths in both themes. These were 452 dashboard and 216 offline combinations. Automated checks cannot certify screen-reader compatibility.

Try the [offline challenge](PORTABLE124.md) using only the keyboard. Check focus after your decision, after **Try again** and when advancing through the five builds. Choose **AI vs. rules** and compare your decision with each calculation. The silent [30-second introduction](../showcase/Release-Intelligence-v13-intro.mp4) has a [six-scene transcript](../showcase/Release-Intelligence-v13-intro.md).

## 12.9 local review

The [view inventory](VERIFICATION11.md#browser-coverage-and-retained-reports) covers 428 dashboard combinations and 108 offline combinations. New views include the four Java stages, a saved PostgreSQL report and a comparison of two decisions. Try the [keyboard and draft recovery exercise](UX129.md) and the [descriptive film transcript](../showcase/Release-Intelligence-v12.9.md). These checks cannot establish full assistive technology compatibility.

## 12.4 local review

The earlier inventory required 404 dashboard and 108 offline combinations. It includes the live database results with SQL expanded, the imported example receipt, the repair comparison and the offline AI audit. See the [film transcript](../showcase/Release-Intelligence-v12.4.md) for scene descriptions. Automated checks cover specific states and cannot certify screen-reader compatibility.

## 12.0 local review

The [view inventory](VERIFICATION11.md#browser-coverage-and-retained-reports) requires 396 dashboard combinations and 96 offline combinations. Each must occur exactly once. All six presentation chapters, the three-policy comparison and the arithmetic walkthrough are included. Use the arrow keys, Pause and Escape in [presentation mode](V12.md). The [descriptive transcript](../showcase/Release-Intelligence-v12.md) covers the silent film. Automated checks do not establish screen-reader compatibility.

## 11.0 local review

The [automated scan](../scripts/accessibility.cjs) includes all five decision views in both themes at 390 and 1360 CSS pixels. An unresolved ARIA attribute warning blocks the scan. The repair scan runs the local controls and waits for the export action. The [browser suite](../e2e/decision11.spec.ts) follows the case at 320 pixels, checks keyboard workspace search and exercises export errors.

For a keyboard review, open **Workspaces**, search for “executive” and press Enter. Tab through the decision steps. Follow the forward buttons and check that the heading receives focus. On Impact, compare the affected count at 1% and 5% exposure. The counts are also given in text. On Repair, confirm that the result is announced before downloading the file. The [film transcript](../showcase/Release-Intelligence-v10.md) describes all eleven scenes. Automated checks cannot establish full assistive technology compatibility.

## 7.0 local review

The [walkthrough](V7.md), [ledger](LEDGER.md), [research](RESEARCH.md) and [intake](INTAKE.md) bring the automated scan to 69 states. Four combinations of theme and width exercise each view. Browser checks also cover 320-pixel layouts and keyboard interaction.

Both the dashboard and portable tour generate the [tagged executive brief](../showcase/Northstar-v7.pdf). The [PDF tests](../e2e/report-tags.ts) check the document language, marked content, heading order, parent links and a five-column table with scoped headers. Text can also be read in the [HTML report](http://127.0.0.1:3000/studio#report). Earlier PDF files below are historical. The checks do not certify PDF/UA or replace screen-reader testing with participants.

## 5.1 local review

The [five-minute walkthrough](INTERVIEW.md) adds five chapters to the [automated checks](../scripts/accessibility.cjs). The 49 screens and states run in both themes at two widths. [Browser coverage](../e2e/briefing.spec.ts) also exercises the 320-pixel layout, chapter focus, direct links, payment controls and AI comparison. The model and contract results expose row and column headers. The printed PDF briefs remain untagged. Use the [case study](CASE_STUDY.md), [walkthrough text](INTERVIEW.md) and interactive HTML report for accessible text alternatives.

## 5.0 local review

The automated checks included 44 screens and states in light and dark at 390 and 1360 CSS pixels. The [guided review tests](../e2e/perspectives.spec.ts) exercise a 320-pixel portable layout, role changes, tab state and path controls. The [launch test](../e2e/launch.spec.ts) covers a nested static URL. The [trial](../e2e/trials.spec.ts) and [independent example](../e2e/independent.spec.ts) tests exercise the new evidence views. See the [results and limitations](V5_RC2_VERIFICATION.md).

The [standalone check](../scripts/portable.cjs) runs ten screens, including the open guide, at 320, 390 and 1360 pixels in both themes. It blocks HTTP, checks for attempted requests, reports script errors and tests overflow. The [contrast follow-up](../scripts/contrast.cjs) samples the rendered background beneath text. Both checks are part of the full suite. To repeat just these checks with Chromium installed, run the commands in this order.

```sh
node scripts/portable.cjs
node scripts/contrast.cjs --portable
```

To check the additional controls by keyboard, open the tour. Tab to **Guided review**, press Enter, choose QA engineer, then vote and open the role view. Toggle each retry and listen for the distinct fault count. Choose **Prepare brief** and verify that the vote carries over. In Architecture, pause the flow and advance one stage. Selecting the public PR path should disable playback. On the trial and benchmark pages, inspect the text and counts without relying on the chart colors.

The earlier Orca walkthrough covers only its listed pages. The sample PDF is untagged. Its recommendation and underlying balances are available as text in the HTML report. A hands-on review with screen-reader users and physical devices remains open.

## 4.2 interactive workspace

The local suite scans 27 routes and states in light and dark at 390 and 1360 CSS pixels. The [automated scan](../scripts/accessibility.cjs) checks the active theme before each analysis. [Browser tests](../e2e/studio.spec.ts) also exercise keyboard-close behavior, all six tour sections at 320 pixels, reduced motion and PDF downloads. The shared command menu supports a keyboard shortcut, arrow navigation and Escape. These checks do not establish conformance for the full application. The downloadable PDF uses selectable text and is untagged. The original recommendations and results remain available in the HTML tour.

## 4.1.0-rc.2 screen-reader exercise

This review covers the synthetic payment investigation and the case ledger. It combines a keyboard walkthrough with an actual screen reader, independent browser assertions and automated scans. It is a targeted engineering check. A full accessibility audit and independent user testing remain open.

## What the screen reader announced

I used Orca 43.1 with Firefox ESR 153.9.0 on Debian in a separate virtual display. I navigated the running Docker demo with key commands, inspected the text Orca sent to its speech service and chose the next action from that output. Audio went to a virtual device. No listener evaluated pronunciation, speed or speech quality.

| Task                    | Interaction                                                | Observed result                                                                                              |
| ----------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Find the incident       | Move by heading in the lab                                 | Orca announced “Evidence lab” at level 1 and “One recorded debit” with “$25 missing” at level 2              |
| Enter the walkthrough   | Tab to **Inspect the evidence** and press Enter            | “Guided investigation region”                                                                                |
| Switch steps            | Tab to **Challenge the repair** and press Enter            | The toggle changed from “not pressed” to “pressed”                                                           |
| Navigate the case table | Move by table in the AI study, then tab through case links | “table with 29 rows 5 columns”, “Case column header”, row 9 and the case 8 link                              |
| Identify the finding    | Traverse the four cells to the right of case 8             | “Change family” → “second timeout”, “Evidence” → “complete”, “Revealing tests” → “repeat”, “Found by” → “3B” |
| Follow the link         | Return to the first cell, press Enter and move by heading  | The comparison opened. Orca announced “Which test would you run first?”                                      |
| Use a narrow menu       | At 200% zoom, activate **Menu**, tab once and press Escape | Orca announced expansion, the Assessment link, then the collapsed Menu button with focus restored            |

Firefox reported 200% zoom in its accessibility tree. The ledger retained its row and column structure and the same case 8 values at that zoom and at the default width. The test display was 1340 × 940 pixels. This is a desktop reflow check.

## Reproduce the walkthrough

1. Start the [Docker demo](../README.md#try-it-locally) or the native app. Open the Evidence lab in Firefox with Orca running.
2. In browse mode use **H** for the investigation headings. Use **Tab** and **Enter** to enter the guide and change steps.
3. Open **AI study**. From the top of the document press **T** until the case ledger is announced. There are two other tables before it. Tab through the links for cases 4, 5 and 8.
4. Navigate adjacent cells with **Alt + Shift + Right Arrow**. Reverse with **Alt + Shift + Left Arrow**. The test desktop initially intercepted these keys. The conflicting window manager shortcuts were removed only in the disposable guest.
5. At 200% zoom repeat the table check. Verify that Escape closes the navigation menu and restores focus. If a form control puts Orca in focus mode, tab to a link to return to browse mode before using structural navigation.

## Other evidence and limits

The [browser suite](BROWSERS.md) also exercises keyboard focus and checks the ledger’s accessibility tree at 320, 390 and 768 CSS pixels. [Automated scans](../scripts/accessibility.cjs) run in Chromium. [Rendered contrast sampling](../scripts/contrast.cjs) follows up on gradients the automated scanner could not evaluate. See the [local verification record](V41_VERIFICATION.md) for results.

The screen-reader walkthrough used one Firefox and Orca pairing. It did not cover physical phones, touch gestures, VoiceOver, NVDA, high contrast themes or every possible reviewer state. Raw browser and screen-reader logs stay outside the repository.
