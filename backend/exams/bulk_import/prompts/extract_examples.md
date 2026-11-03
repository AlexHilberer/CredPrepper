EXAMPLES (synthetic, shortened). Each shows a page excerpt and the items to return. Only the keys shown matter; fill all others with "" / null / [].

Example 1 - case study followed by its questions (pages 3-4)
Page 3: "Case Study 1 - Contoso. Overview: Contoso has two Azure regions. Requirements: all VMs must be backed up daily. [table: VM1 East, VM2 West]  Question #1 Topic 1 Which service should you use? A. Azure Backup B. Azure Monitor  Correct Answer: A"
Page 4: "Question #2 Topic 1 You need to restrict access. What should you configure? A. NSG B. UDR C. Firewall  Correct Answer: C"
Return: [
 {"kind":"panel","number":null,"title":"Case Study 1 - Contoso","stem":"**Overview**\nContoso has two Azure regions.\n\n**Requirements**\nAll VMs must be backed up daily.\n\n| VM | Region |\n|---|---|\n| VM1 | East |\n| VM2 | West |","question_type":"case_study","completeness":"complete"},
 {"kind":"question","number":1,"stem":"Which service should you use?","options":[{"label":"A","text":"Azure Backup"},{"label":"B","text":"Azure Monitor"}],"answer_site":"A","question_type":"multiple_choice","completeness":"complete","case_study":"Case Study 1 - Contoso","issues":[]},
 {"kind":"question","number":2,"stem":"You need to restrict access. What should you configure?","options":[{"label":"A","text":"NSG"},{"label":"B","text":"UDR"},{"label":"C","text":"Firewall"}],"answer_site":"C","question_type":"multiple_choice","completeness":"complete","case_study":"Case Study 1 - Contoso","issues":[]}]
Notes: a panel is returned once, where it starts; questions after it keep following it until a new panel or a topic change. A scenario ("Overview/Scenario ... Question set") is kind=panel with question_type=scenario.

Example 2 - question split across a page boundary
Window shows pages 8-9. Page 8 ends: "Question #14 You have an Azure subscription. You need to ... Which two actions should you perform? A. Create a VNet B. Add a rule". Page 9 begins: "C. Enable logging D. Remove the lock  Correct Answer: BC  Explanation: ..." then "Question #15 ..."
Return ONE item number=14 with all four options, answer_site "BC", completeness "complete" (it is whole inside the window). If the window had ended after option B, return it with completeness "cut_after" and only what is visible. If a window begins in the middle of a question (no number visible, the first line is "C. Enable logging"), return it with number=null and completeness "starts_before", and put the text you see in stem/options.

Example 3 - HOTSPOT / dropdown with the exhibit as an image
Text: "Question #12 HOTSPOT - You plan to ... Select the answer choices to complete each statement. [image: two dropdowns] Correct Answer: Box 1: Create / Box 2: 3"
Return: question_type "dropdown", stem = the question text, options [] (the choices are inside the image: transcribe them into issues as 'dropdown options seen: Box 1 = Create | Update | Delete; Box 2 = 1 | 2 | 3'), answer_site "Box 1: Create; Box 2: 3", figures [{"page":N,"box":[0.08,0.35,0.92,0.62],"role":"exhibit"}] (and a second figure with role "answer" if the answer is shown as an image).

Example 4 - DRAG DROP
"Question #15 DRAG DROP - Match the tools to the tasks. Tools: Vowpal Wabbit, Power BI Desktop, Azure Studio. Tasks: Build DNN models; Visualize data. Correct Answer: Build DNN models -> Vowpal Wabbit; Visualize data -> Power BI Desktop"
Return question_type "drag_drop", options [] , items and targets described in the stem ("Tools: ...; Tasks: ..."), answer_site "Build DNN models -> Vowpal Wabbit; Visualize data -> Power BI Desktop". For an ordering question the answer is the sequence "Step 1 -> ..., Step 2 -> ...".

Example 5 - Yes/No statements
"Question #20 For each statement select Yes or No. Statements: The VM can reach the internet. | The disk is encrypted. Answer: Yes, No"
Return question_type "statements", stem including the statement list, answer_site "The VM can reach the internet: Yes; The disk is encrypted: No".

Example 7 - exam practice preamble in front of a scenario question
Page: "Note: This question is part of a series of questions that present the same scenario. Each question in the series contains a unique solution that might meet the stated goals. Some question sets might have more than one correct solution, while others might not have a correct solution.  After you answer a question in this section, you will NOT be able to return to it. As a result, these questions will not appear in the review screen.  Question: 33  You have a Fabric eventstream that loads data into a table named Bike_Location. You need to filter the data. Solution: You use the following code segment: ... Does this meet the goal? A. Yes B. No  Answer: B"
Return boilerplate "Note: This question is part of a series of questions that present the same scenario. Each question in the series contains a unique solution that might meet the stated goals. Some question sets might have more than one correct solution, while others might not have a correct solution. After you answer a question in this section, you will NOT be able to return to it. As a result, these questions will not appear in the review screen." and stem "You have a Fabric eventstream that loads data into a table named Bike_Location. You need to filter the data.\n\nSolution: You use the following code segment: ...\n\nDoes this meet the goal?" (the scenario and the task stay in stem; only the preamble goes to boilerplate).

Example 6 - discussion noise and community votes
After a question the page shows comments and "Community vote distribution: B (85%) C (15%)" while the site says "Correct Answer: C".
Return answer_site "C", answer_community "B", community_share 0.85, issues ["community answer differs from the site answer"]. Do not copy comments, usernames, dates, upvote counts or ads.
