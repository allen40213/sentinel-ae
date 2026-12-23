# Access help in Sentinel AE

Use **Check screen** in the header to inspect the current Sentinel view. On narrow screens the shield button is named “Check this Sentinel screen for access barriers.” On Talk, **Get access help** opens the dedicated browser and Mac checks. You can also start in **Access help** from the main navigation.

## Help me now

1. Open a page in Sentinel’s dedicated browser using the existing computer workspace. In Access help choose **Check Sentinel’s browser**. On a call, try “Check your browser for access barriers. Give me one workaround first.” The browser is separate from your everyday browser.
2. For a Mac app, use the companion during a call. Bring the permitted test window forward and say “Use this window.” Return to Sentinel during the call and choose **Check Mac window**. This reads a limited accessibility tree. Some remote and secure windows expose little or nothing. The companion does not operate host controls.
3. Check **Try this first**. Navigate by headings to **Reading view**. Choose errors and updates, headings, controls or text. Find a phrase locally or enlarge text. On devices with an English local speech voice, listen outside a call. You can also use a screen reader. Do not act on an unnamed control until you know its purpose.
4. After a change, **Check again** rescans the current browser page or bound Mac window. Compare the same task and verify it yourself. A missing finding is not proof of a fix. For Sentinel screens, return to the view and check the screen again.
5. If the scanner missed the barrier, choose **Report keyboard trouble** or **Describe another barrier**. No existing ticket is needed.

## Developer review

The scan uses a subset of axe-core rules for the top-level web document, checking names, alternatives, contrast, headings, hidden focus and keyboard ordering. An incomplete check needs human investigation. A Mac check looks for potentially unnamed native controls. The reading view is a bounded local snapshot. A report starts from fixed guidance and counts. Add fictional reproduction steps, product version and optional access method before sharing. Public reports can be permanent.

A voice or chat request such as “Prepare feedback for finding one” stages a draft from a recent browser check. Open **Access help** within two minutes. The model cannot approve reports. Confirm the real recipient independently. Never copy sensitive records, credentials, private URLs or work screens. For internal applications use the approved internal support channel.

- **Save privately** downloads a text file. Protect it on this device.
- **GitHub draft** requires a verified owner/repository. Approve the handoff, open the draft and select Submit on GitHub. The draft travels in the link and may be recorded in history. For sensitive reports, avoid links and use an approved private channel.
- **Email draft** opens the chosen address in the device’s email handler after review. Send separately in the mail client. Long drafts may exceed client URL limits. Use private export if needed.
- **Direct GitHub** appears only if the server has both SENTINEL_REPORT_REPOS (comma-separated owner/repository list) and SENTINEL_REPORT_TOKEN set in its private environment before startup. Use a dedicated credential limited to the intended repositories with issue write permission. Never paste it in chat or a report. See [GitHub issue creation](https://docs.github.com/en/rest/issues/issues#create-an-issue). The browser never receives this credential. This is separate from the conversation provider key.

Direct review displays the exact recipient, channel, title and text. Editing or canceling invalidates the review. Reviews expire in two minutes. Only **Approve and post issue** attempts a direct POST. A confirmed receipt requires the expected new issue URL, number, title and body. If the connection drops, inspect the repository before doing anything else. Duplicate protection is in memory and does not survive a server restart. Leaving the page cannot recall a request already sent.

## Privacy and limits

A voice check shares general findings and guidance with the configured conversation service. The tool does not return page text, URLs, selectors or screenshots to that model. Spoken words still use hosted conversation. Local assistance can contain sensitive text. A recent agent snapshot is retained in local server memory for up to two minutes. Close the view to clear its displayed snapshot. The report service keeps pending reviews in memory. Credential detection is incomplete. Check the exact text yourself.

This workflow offers temporary help and a source-level recommendation. It cannot establish legal compliance, repair third-party software, verify arbitrary developer identities or guarantee delivery through a separate email client. There is no background monitoring of issue resolution.

## Verify locally

Run npm test, npm run build and node scripts/smoke-access.mjs after installing Chromium. The smoke check uses a synthetic web page and simulated GitHub receipt. It never sends a real issue. Confirm keyboard, speech and screen reader behavior separately in your environment.
