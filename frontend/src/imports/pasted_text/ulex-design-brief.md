Design and prototype a complete responsive web-based Learning Management System called "ULex" (University Language Learning Experience).

ULex is an AI-driven English learning platform developed for UPT Bahasa Universitas Klabat (UNKLAB).

The design must feel friendly, modern, colorful, educational, and approachable while remaining professional enough for a university environment.

IMPORTANT:
ULex is NOT a gamified linear learning application like Duolingo.

Do NOT create a system where:
- chapters are locked,
- students must complete Chapter 1 before Chapter 2,
- students follow a fixed learning path,
- students earn hearts/lives,
- students collect coins,
- students have game-like streak mechanics as the main interaction,
- exercises are permanently predefined for everyone,
- teachers manually create every AI exercise.

Instead, ULex uses a flexible learning structure:

CHAPTER → MATERIAL → SKILL → PERSONALIZED AI-GENERATED EXERCISE → RESULT → PROGRESS

Students can freely select any available chapter and any available learning material.

Teachers manage and upload learning materials.

Exercises are generated on demand when a student wants to practice.

The generated exercise must adapt to the student's current learning level and selected language skill.

The four main skills are:
1. Listening
2. Speaking
3. Reading
4. Writing

AI should be present as an intelligent supporting layer, not as a flashy visual gimmick.

==================================================
1. CORE PRODUCT CONCEPT
==================================================

ULex has three main roles:

1. STUDENT
2. TEACHER
3. ADMIN

Each role has a different dashboard and responsibility.

STUDENT:
- Practice English
- Select chapter
- Select learning material
- Select language skill
- Generate personalized exercise
- Complete exercise
- Receive result and feedback
- View progress
- View exercise history

TEACHER:
- Manage learning materials
- Organize materials by chapter
- Upload PDF materials
- View students
- Monitor student performance
- View learning analytics
- Review student progress
- Submit level recommendations

ADMIN:
- Manage student registrations
- Approve students
- Manage students
- Manage teachers
- Manage classes
- Manage learning levels
- Review teacher level recommendations
- Update student levels

==================================================
2. DESIGN DIRECTION
==================================================

Visual style:

Friendly + colorful + clean + modern educational SaaS.

The UI should feel:
- welcoming
- lightweight
- smooth
- intuitive
- trustworthy
- academically appropriate
- modern
- easy to understand

Avoid:
- excessive gradients
- excessive glassmorphism
- neon colors
- childish illustrations
- overly saturated colors
- excessive animations
- cluttered dashboards
- excessive cards
- gaming UI
- futuristic AI interfaces
- overly technical AI terminology

Use:
- soft rounded cards
- subtle shadows
- generous whitespace
- clear typography hierarchy
- soft accent colors
- friendly icons
- progress bars
- progress rings where appropriate
- clean charts
- subtle hover effects
- smooth page transitions
- clear button hierarchy
- consistent spacing
- accessible contrast

Color direction:
Use a neutral/light background with a soft educational color palette.

Suggested accent mapping:
- Listening = blue
- Speaking = violet/purple
- Reading = green
- Writing = warm orange

These colors should be used as subtle accents, not as full-page backgrounds.

Use one consistent design system across Student, Teacher, and Admin interfaces.

==================================================
3. GLOBAL DESIGN SYSTEM
==================================================

Create a complete design system including:

Typography:
- modern sans-serif
- strong heading hierarchy
- readable body text
- comfortable line height

Components:
- Buttons
- Inputs
- Select dropdowns
- Search
- Tabs
- Cards
- Tables
- Badges
- Progress bars
- Progress rings
- Modal dialogs
- Toast notifications
- Breadcrumbs
- Dropdown menus
- Tooltips
- File upload areas
- Audio players
- Recording controls
- Charts
- Empty states
- Loading states
- Error states
- Success states
- Confirmation dialogs

Buttons should have clear hierarchy:

Primary:
- Start Practice
- Generate Practice
- Upload Material
- Submit Answer
- Approve
- Update Level

Secondary:
- View Material
- View Details
- Cancel
- Back

Destructive:
- Delete
- Reject

Use smooth but subtle transitions around 150–250ms.

==================================================
4. GLOBAL LAYOUT
==================================================

Desktop layout:

Left sidebar navigation.

Sidebar:
- ULex logo
- Role indicator
- Navigation menu
- User profile at bottom

Main area:
- Page header
- Breadcrumb when useful
- Main content
- Responsive content area

Student navigation:
- Dashboard
- Practice
- Progress
- History
- Profile

Teacher navigation:
- Dashboard
- Materials
- Students
- Analytics
- Level Recommendations
- Profile

Admin navigation:
- Dashboard
- Registrations
- Students
- Teachers
- Classes
- Levels
- Recommendations
- Profile

Mobile:
Replace desktop sidebar with:
- compact top navigation
- hamburger menu
- bottom navigation for the most important Student actions where appropriate

The interface must remain fully usable on mobile.

==================================================
5. AUTHENTICATION
==================================================

Create:

1. Landing Page
2. Login
3. Student Registration
4. Forgot Password
5. Password Reset
6. Authentication states

Landing page should introduce:

ULex
AI-Driven English Learning Experience

Short description:
A personalized English learning platform where students can practice based on their learning level and selected learning materials.

Primary CTA:
Get Started

Secondary CTA:
Sign In

Do not make the landing page overly promotional.

Keep it educational and university-oriented.

==================================================
6. STUDENT DASHBOARD
==================================================

Create a friendly and simple Student Dashboard.

Header:

"Good morning, [Student Name] 👋"

Subheading:
"Ready to practice your English today?"

Show current level:

YOUR LEVEL
Intermediate

Include a small supporting text:
"Your current learning level"

Do not imply that the level automatically changes.

Then create:

QUICK PRACTICE

Four skill cards:

Listening
Speaking
Reading
Writing

Each card should include:
- icon
- skill name
- short description
- subtle accent color

Important:
Clicking a skill should NOT immediately generate an exercise.

It should guide the student toward selecting:
Chapter → Material → Skill.

Then show:

YOUR PROGRESS

Four progress indicators:

Listening
72%

Speaking
64%

Reading
81%

Writing
70%

Use clean progress bars or rings.

Then:

RECENT PRACTICE

Show recent activities:
- date
- chapter
- material
- skill
- score

CTA:
View History

Also include:
Continue Practice

But "Continue Practice" must not imply a linear chapter progression.

==================================================
7. STUDENT PRACTICE FLOW
==================================================

This is one of the most important flows in the entire system.

The flow must be:

Student Dashboard
↓
Practice
↓
Choose Chapter
↓
Choose Material
↓
Material Detail
↓
Choose Skill
↓
Generate Personalized Practice
↓
Exercise
↓
Submit
↓
AI Processing
↓
Result & Feedback
↓
Save Progress
↓
History / Progress

Do NOT skip the Chapter and Material selection.

==================================================
8. STUDENT — CHOOSE CHAPTER
==================================================

Page title:

Practice

Subtitle:
"Choose a chapter to begin."

Display all available chapters.

Example:

Chapter 01
Introduction

3 Materials

Chapter 02
Daily Conversation

2 Materials

Chapter 03
Grammar Basics

4 Materials

Important:

ALL CHAPTERS ARE AVAILABLE.

Do NOT use:
- locked chapters
- progress gates
- percentage completion requirements
- "Complete previous chapter"
- XP requirements
- level gates

Students can freely choose any chapter.

Each chapter card should show:
- chapter number
- chapter title
- short description if available
- number of materials
- subtle progress indicator if useful

Progress must represent learning history, NOT access restrictions.

==================================================
9. STUDENT — CHOOSE MATERIAL
==================================================

After selecting a chapter:

Show:

Chapter 02
Daily Conversation

Learning Materials

Display multiple PDF materials.

Example:

Daily Conversation
Daily_Conversation.pdf
8.4 MB

[View Material]

Conversation Expressions
Conversation_Expressions.pdf
4.2 MB

[View Material]

Students must select a specific material before starting practice.

Do not immediately generate exercises after selecting a chapter.

==================================================
10. STUDENT — MATERIAL DETAIL
==================================================

Create a Material Detail page.

Header:

Daily Conversation

Chapter 02 · Daily Conversation

Show:
- material title
- teacher-provided description
- PDF viewer/preview
- file information
- file name
- file size

Below the material:

"Ready to practice?"

Supporting text:

"This material will be used as context for your personalized practice."

Show:

YOUR LEVEL
Intermediate

Then:

CHOOSE A SKILL

Listening
Understand spoken English.

Speaking
Practice expressing your ideas.

Reading
Practice reading comprehension.

Writing
Practice written communication.

Each skill should be selectable.

==================================================
11. PERSONALIZED PRACTICE CONFIGURATION
==================================================

After selecting a skill, show a confirmation/configuration screen.

Example:

Personalized Practice

Material:
Daily Conversation

Skill:
Speaking

Your Level:
Intermediate

Supporting message:

"Your practice will be generated based on this material and adapted to your current learning level."

Primary CTA:

Generate Practice

Do not expose technical AI settings.

Do not allow students to configure:
- AI model
- temperature
- system prompt
- tokens
- technical parameters

The AI should handle difficulty adaptation automatically.

==================================================
12. AI GENERATION STATE
==================================================

When generating the exercise, show a calm loading state.

Example:

Creating your practice...

✓ Understanding selected material

✓ Adapting to Intermediate level

✓ Preparing Speaking activity

Creating your personalized exercise...

Use subtle animation.

Do not make this screen look like a futuristic AI laboratory.

The AI is a supporting function.

After completion:

Practice Ready!

CTA:
Start Practice

==================================================
13. PERSONALIZED EXERCISES
==================================================

Exercises are NOT static shared content.

Each student receives a personalized exercise based on:
- selected material
- current student level
- selected skill
- learning context

Do not imply that all students receive identical questions.

However, avoid excessive personalization that makes the system unnecessarily complicated.

The AI should generate an appropriate amount of exercise content.

Do not generate excessive numbers of questions.

==================================================
14. LISTENING EXERCISE
==================================================

Create a focused Listening Practice interface.

Header:

Listening Practice

Chapter 02 · Daily Conversation

Level:
Intermediate

Show a large audio player:

Play
Progress bar
Current time
Duration

Supporting text:

"Listen carefully and answer the questions below."

Important:
Do NOT show the original source transcript while the student is listening.

Then:

Question 1 of 5

Question text

Answer options

Next Question

At the end:

Submit Practice

Allow reasonable replay functionality.

Keep the interface focused on listening rather than visual reading.

==================================================
15. SPEAKING EXERCISE
==================================================

Create a Speaking Practice interface.

Header:

Speaking Practice

Chapter 02 · Daily Conversation

Level:
Intermediate

Prompt:

"Talk about your daily routine and explain one activity you enjoy doing."

Show:

Preparation

"Take a moment to organize your thoughts."

Then a large recording interface.

Microphone icon

00:18

Recording waveform

[Stop Recording]

After recording:

Your Response

Audio player

[Record Again]

[Submit Answer]

After submission:
- process recording
- transcribe speech
- evaluate text-based aspects
- provide feedback

Do not claim that the system performs complete pronunciation assessment.

==================================================
16. READING EXERCISE
==================================================

Create a two-column desktop layout.

Left:
Reading Material / Passage

Right:
Questions

Example:

Reading Practice

Chapter 02 · Daily Conversation

Passage

[reading content]

Question 1 of 5

What is the main idea of the passage?

Answer options

[Previous]
[Next]

On mobile:
Stack passage above questions.

==================================================
17. WRITING EXERCISE
==================================================

Create:

Writing Practice

Chapter 02 · Daily Conversation

Prompt:

"Write a short response based on the selected learning material."

Large text editor:

Start writing here...

Show:

Words: 87

Do not make word count the main scoring mechanism.

CTA:

Submit Answer

After submission:
Show AI-assisted feedback.

Feedback categories can include:
- Content
- Organization
- Vocabulary
- Grammar

Keep feedback understandable and educational.

==================================================
18. RESULT PAGE
==================================================

Create a polished Result page.

Header:

Practice Complete! 🎉

Show:

82%

Overall Score

Then:

Correct Answers
8 / 10

Time
06:24

Skill:
Reading

Chapter:
Chapter 02

Material:
Daily Conversation

Then:

WHAT WENT WELL

"You identified the main ideas correctly."

NEEDS MORE PRACTICE

"Questions involving contextual vocabulary were more challenging."

Then:

AI Feedback

Keep the AI feedback concise and useful.

Do not overwhelm the student with long AI-generated paragraphs.

Primary CTA:

Try Another Practice

Secondary:

Back to Material

Also:

View Progress

==================================================
19. STUDENT PROGRESS
==================================================

Create:

My Progress

Show overall progress:

Overall Performance
76%

Then four skill progress cards:

Listening
72%

Speaking
64%

Reading
81%

Writing
70%

Then:

Performance Over Time

Use a clean line chart.

Then:

Recent Improvements

Example:
Reading +8%
Writing +5%

Then:

Areas to Practice

Example:
- Contextual vocabulary
- Speaking response completeness
- Grammar consistency

Progress must be based on recorded learning activities.

==================================================
20. STUDENT HISTORY
==================================================

Create:

Practice History

Use a clean table on desktop and cards on mobile.

Columns:

Date
Chapter
Material
Skill
Level
Score

Example:

Aug 27
Chapter 02
Daily Conversation
Speaking
Intermediate
78%

Aug 26
Chapter 01
Introduction
Reading
Intermediate
84%

Allow filters:
- Chapter
- Skill
- Date

Clicking an item opens Practice Details.

Practice Details should show:
- exercise
- submitted answer
- score
- feedback
- transcript when applicable
- attempt information

==================================================
21. TEACHER DASHBOARD
==================================================

Teacher Dashboard should feel more analytical and administrative than Student Dashboard.

Header:

"Good morning, [Teacher Name] 👋"

Cards:

Students
20

Materials
12

Average Score
78%

Students Needing Attention
3

Then:

Class Performance

Show:
- Listening
- Speaking
- Reading
- Writing

Use a clean chart.

Then:

Recent Student Activity

Show:
Student
Chapter
Skill
Score
Date

Then:

Students Needing Attention

Example:
Student name
Current level
Recent performance
Reason

CTA:
View Student

==================================================
22. TEACHER — MATERIAL MANAGEMENT
==================================================

This is a critical feature.

Teacher manages learning materials by chapter.

Page:

Learning Materials

Show chapter filters:

All Chapters
Chapter 01
Chapter 02
Chapter 03

Display:

Chapter 02 — Daily Conversation

3 Materials

Material cards:

Daily Conversation
Daily_Conversation.pdf
8.4 MB
Added Aug 24, 2026

[View]

[More]

Another material:

Conversation Expressions
Conversation_Expressions.pdf
4.2 MB

[View]

[More]

Primary CTA:

+ Add Material

==================================================
23. TEACHER — ADD MATERIAL
==================================================

IMPORTANT:

The teacher must NOT simply click a generic upload button and immediately upload a file.

The upload flow must explicitly associate the material with a chapter.

Flow:

Teacher Materials
↓
Add Material
↓
Choose Chapter
↓
Material Information
↓
Upload PDF
↓
Review
↓
Upload Material
↓
Success

Create a dedicated Add Material page or modal.

STEP 1:

Choose Chapter

Dropdown:

Select Chapter

Example:

Chapter 02 — Daily Conversation

STEP 2:

Material Information

Material Title

[Daily Conversation]

Description

[Short description...]

STEP 3:

Upload PDF

Large drag-and-drop upload area.

Display:

PDF only
Maximum file size: 20 MB

Upload area:

Drop your PDF here

or

[Browse Files]

After selecting:

Daily_Conversation.pdf

8.4 MB

✓ File ready

Show upload progress when uploading.

Validation:
- only PDF
- maximum 20 MB
- clear error message if invalid
- prevent upload if over 20 MB

Example error:

"File is too large. Please upload a PDF smaller than 20 MB."

Then:

[Cancel]
[Upload Material]

==================================================
24. TEACHER — MATERIAL SUCCESS
==================================================

After successful upload:

Show success state:

Material uploaded successfully

Daily Conversation.pdf

Chapter:
Chapter 02 — Daily Conversation

"This material is now available for student practice."

Buttons:

View Material

Back to Materials

IMPORTANT:

Do NOT show:
Generate Exercise

Teachers do not manually generate the personalized exercise.

Exercises are generated when students request practice.

==================================================
25. TEACHER — STUDENT LIST
==================================================

Page:

Students

Table:

Student
Level
Average Score
Practice Activity
Status

Example:

Maria Johnson
Intermediate
81%
18 practices
Active

John Doe
Intermediate
64%
9 practices
Needs Attention

Click a student.

==================================================
26. TEACHER — STUDENT ANALYTICS
==================================================

Student Detail:

Maria Johnson

Current Level:
Intermediate

Overall Performance:
81%

Skill Performance:

Listening 78%
Speaking 83%
Reading 86%
Writing 76%

Show:

Performance Over Time

Clean line chart.

Then:

Practice History

Filters:
- Skill
- Chapter
- Date

Show:
- score
- number of attempts
- completion
- recent performance

Then:

Common Areas to Improve

Example:
Vocabulary
Grammar
Speaking response completeness

Analytics should provide useful information rather than excessive charts.

==================================================
27. TEACHER — LEVEL RECOMMENDATION
==================================================

Teacher must NOT directly change the student's level.

Create:

Level Recommendation

Current Level:
Beginner

Recommended Level:
Intermediate

Reason:

"Student has demonstrated consistent improvement and performance across recent exercises."

Show relevant performance summary.

CTA:

Submit Recommendation

After submission:

Recommendation sent to Admin

Status:
Pending Admin Review

Important:

Teacher recommends.

Admin reviews and updates.

Do not create an automatic level change.

==================================================
28. ADMIN DASHBOARD
==================================================

Admin interface should be structured, clean, and administrative.

Header:

Admin Dashboard

Cards:

Pending Registrations
4

Students
18

Teachers
2

Active Classes
1

Then:

Recent Registrations

Level Recommendations

System Overview

Keep this dashboard practical.

==================================================
29. ADMIN — REGISTRATIONS
==================================================

Page:

Student Registrations

Table:

Student
Registration Date
Payment Status
Status
Action

Example:

Alex Johnson
Aug 25, 2026
Confirmed
Pending

[Review]

Registration Detail:

Student information

Registration information

Payment confirmation information

Actions:

Approve Student

Reject

Use confirmation dialogs for important actions.

==================================================
30. ADMIN — STUDENTS
==================================================

Student management table:

Name
Email
Level
Class
Status
Actions

Actions:
View
Edit
Deactivate where applicable

Student Detail:
- account information
- current level
- class
- learning activity summary

==================================================
31. ADMIN — TEACHERS
==================================================

Teacher management:

Name
Email
Assigned Class
Status
Actions

Allow admin to:
- view teacher
- edit teacher
- manage assignment

==================================================
32. ADMIN — CLASS MANAGEMENT
==================================================

Create:

Classes

Show the class used by the system.

Example:

English Course — Class A

Teacher:
John Doe

Students:
18 / 20

Show student list.

Allow:
- assign teacher
- assign students
- remove assignment

Do not make the interface imply a large multi-campus LMS.

==================================================
33. ADMIN — LEVEL MANAGEMENT
==================================================

Create:

Learning Levels

Display available levels.

Use the actual levels configured by the system.

Each level can show:
- level name
- short description
- number of students

Do not invent complex level progression systems.

==================================================
34. ADMIN — LEVEL RECOMMENDATIONS
==================================================

Page:

Level Recommendations

Table:

Student
Current Level
Recommended Level
Teacher
Date
Status

Example:

Maria Johnson
Beginner
Intermediate
John Doe
Aug 27
Pending

Click:

Review Recommendation

Show:
- student profile
- current level
- recommended level
- teacher
- performance summary
- skill performance
- progress trend
- reason for recommendation

Actions:

Update Level

Reject Recommendation

Important:

The Admin makes the final level update.

After update:

✓ Student level updated successfully.

The new level should then be used by future personalized exercise generation.

==================================================
35. EMPTY STATES
==================================================

Create polished empty states.

Student:
"No practice yet"
"Choose a chapter and material to start practicing."

Teacher:
"No materials yet"
"Add a learning material to make it available for students."

Admin:
"No pending registrations"

Do not leave blank white spaces.

==================================================
36. ERROR STATES
==================================================

Create meaningful errors.

PDF too large:
"File is too large. Maximum size is 20 MB."

Invalid file:
"Please upload a PDF file."

Failed upload:
"Something went wrong while uploading your material. Please try again."

AI generation failure:
"We couldn't generate your practice right now. Please try again."

Microphone permission:
"Microphone access is required for speaking practice."

Network:
"Your connection appears to be unstable."

Errors should be friendly and actionable.

==================================================
37. LOADING STATES
==================================================

Use skeleton loading for:
- dashboards
- student tables
- analytics
- material lists

Use specialized loading for AI exercise generation.

Do not use excessive spinning loaders.

==================================================
38. SUCCESS STATES
==================================================

Use subtle toast notifications and inline confirmation.

Examples:

"Material uploaded successfully."

"Practice completed successfully."

"Recommendation submitted."

"Student approved."

"Level updated successfully."

==================================================
39. AI UX PRINCIPLES
==================================================

AI must feel integrated but invisible when possible.

Do NOT constantly display:
"Powered by GPT"
"AI is thinking"
"GPT generated..."
"Artificial Intelligence..."

Instead use subtle language:

"Personalized for your level"

"Generated from your selected material"

"AI Feedback"

AI functionality should support learning.

AI should not dominate the visual design.

==================================================
40. RESPONSIVE DESIGN
==================================================

Design both desktop and mobile layouts.

Desktop:
- sidebar
- wide content
- two-column layouts where useful
- tables
- charts

Tablet:
- collapsible sidebar
- adaptive cards
- simplified tables

Mobile:
- top navigation
- bottom navigation where appropriate
- stacked cards
- full-width buttons
- readable typography
- touch-friendly controls

Exercise interfaces must be especially optimized for mobile.

Speaking:
Large microphone button.

Listening:
Large audio controls.

Writing:
Large text input.

Reading:
Readable passage width.

==================================================
41. ACCESSIBILITY
==================================================

Use:
- readable contrast
- keyboard-friendly controls
- visible focus states
- meaningful labels
- accessible buttons
- sufficient touch target sizes
- icons paired with text when necessary

Do not rely only on color to communicate status.

==================================================
42. MOTION AND INTERACTION
==================================================

Use smooth and subtle animations.

Examples:
- card hover
- progress animation
- page transitions
- modal transitions
- upload progress
- exercise transition
- success animation

Avoid:
- bouncing UI
- excessive parallax
- distracting motion
- game-like animations

Motion should make the interface feel polished.

==================================================
43. IMPORTANT INFORMATION ARCHITECTURE
==================================================

The core relationship must always remain visually clear:

CHAPTER
   ↓
MATERIAL
   ↓
SKILL
   ↓
PERSONALIZED PRACTICE
   ↓
RESULT
   ↓
PROGRESS

Teacher:

CHAPTER
   ↓
MATERIAL
   ↓
PDF UPLOAD

Student:

CHAPTER
   ↓
MATERIAL
   ↓
SKILL
   ↓
AI PERSONALIZED EXERCISE

Admin:

USER
   ↓
CLASS
   ↓
LEVEL
   ↓
LEVEL RECOMMENDATION
   ↓
FINAL LEVEL UPDATE

==================================================
44. IMPORTANT BUSINESS RULES
==================================================

Follow these rules strictly:

1. Teacher uploads learning materials.

2. Student does NOT upload learning materials.

3. Each chapter can contain multiple PDF materials.

4. Each uploaded material must belong to a specific chapter.

5. Maximum PDF size is 20 MB.

6. PDF upload must validate file type and size.

7. Teacher does NOT manually generate exercises.

8. Students freely choose any chapter.

9. Chapters are never locked.

10. Students choose a specific material inside a chapter.

11. Students choose one of four skills:
Listening
Speaking
Reading
Writing

12. Exercise generation happens when the student requests practice.

13. Exercise is personalized according to the student's current level.

14. Different student levels should not automatically receive the exact same exercise.

15. Avoid excessive AI-generated content.

16. AI-generated exercises should remain focused and manageable.

17. Student level can be displayed in the UI.

18. Teacher can monitor student performance.

19. Teacher can submit level recommendations.

20. Teacher does not directly change the level.

21. Admin reviews level recommendations.

22. Admin performs the final level update.

23. The updated level becomes relevant to future personalized exercises.

24. Progress is based on actual learning activity.

25. Progress does not control chapter access.

26. Do not implement a linear chapter unlocking system.

==================================================
45. DATA RELATIONSHIPS TO REFLECT VISUALLY
==================================================

The UI should communicate these conceptual relationships:

Student
→ has a Level
→ belongs to a Class
→ performs Exercises
→ produces Results
→ creates Progress
→ contributes to Analytics

Teacher
→ belongs to a Class
→ manages Materials
→ monitors Students
→ reviews Analytics
→ submits Level Recommendations

Admin
→ manages Students
→ manages Teachers
→ manages Classes
→ manages Levels
→ approves registrations
→ reviews recommendations

Material
→ belongs to a Chapter
→ is a PDF
→ can be used as AI context for exercise generation

Exercise
→ belongs to a Skill
→ uses selected Material
→ adapts to Student Level
→ produces a Result
→ contributes to Progress

==================================================
46. PAGE LIST TO DESIGN
==================================================

Create all of the following pages/screens:

AUTH:
1. Landing
2. Login
3. Student Registration
4. Forgot Password
5. Reset Password

STUDENT:
6. Student Dashboard
7. Practice — Choose Chapter
8. Practice — Choose Material
9. Material Detail
10. Choose Skill
11. Generate Personalized Practice
12. Listening Exercise
13. Speaking Exercise
14. Reading Exercise
15. Writing Exercise
16. Exercise Result
17. Progress
18. History
19. Practice Details
20. Student Profile

TEACHER:
21. Teacher Dashboard
22. Materials
23. Add Material — Choose Chapter
24. Add Material — Information
25. Add Material — PDF Upload
26. Upload Success
27. Material Detail
28. Students
29. Student Analytics
30. Student Practice History
31. Level Recommendation
32. Recommendation Submitted
33. Teacher Profile

ADMIN:
34. Admin Dashboard
35. Registrations
36. Registration Detail
37. Students
38. Student Detail
39. Teachers
40. Teacher Detail
41. Classes
42. Class Detail
43. Levels
44. Level Recommendations
45. Recommendation Review
46. Level Updated
47. Admin Profile

SYSTEM STATES:
48. Empty States
49. Loading States
50. Error States
51. Success Toasts
52. Confirmation Modals
53. Delete Confirmation
54. Logout Confirmation

==================================================
47. UX QUALITY REQUIREMENT
==================================================

The interface should feel like a real production-ready university LMS, not a generic AI-generated dashboard.

Prioritize:

1. Clear information hierarchy
2. Simple navigation
3. Consistent design
4. Smooth interaction
5. Strong visual feedback
6. Educational clarity
7. Responsive behavior
8. Accessibility
9. Appropriate use of color
10. Minimal cognitive overload

Every screen must have a clear primary action.

Avoid showing too much information at once.

Use progressive disclosure when necessary.

==================================================
48. FINAL DESIGN CHARACTER
==================================================

The final ULex interface should communicate:

"Learning English is simple, flexible, and personalized."

It should feel:

Friendly
Modern
Colorful
Academic
Personalized
Smooth
Clean
Approachable

It should NOT feel:

Gamified
Childish
Overly technical
Overly futuristic
Cluttered
Corporate
Generic
Like a Duolingo clone

The most important visual and interaction principle is:

Students are free to choose what they want to practice,
while AI adapts the exercise to their current level.

Teachers organize the learning materials,
while Admin manages users, classes, levels, and institutional control.

Design the entire system as one coherent product with a consistent design system and responsive behavior.