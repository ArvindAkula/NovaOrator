# Requirements Document

## Introduction

NovaOrator is an AI-powered Speech and Debate coaching platform that provides real-time speech capture, transcription, rubric-based scoring, and actionable feedback. The platform serves students (including minors), educators, and debate enthusiasts by offering multiple debate/speech format modes, multi-agent AI coaching (Coach, Judge, Opponent, Speechwriter), gamified practice, and accessibility features. Privacy and safety are paramount given the target audience includes minors.

## Glossary

- **NovaOrator**: The overall AI-powered Speech and Debate coaching platform
- **Student**: A user who records speeches, participates in drills, and receives feedback
- **Educator**: A user who manages student access and reviews aggregated progress
- **Speech_Capture_Module**: The component responsible for recording audio from the browser or mobile microphone
- **Transcription_Engine**: The component that converts captured audio into text transcripts, using streaming where supported
- **Scoring_Engine**: The component that evaluates a transcript against a rubric and produces numeric scores with justifications
- **Feedback_Generator**: The component that produces timestamped, actionable feedback from scored transcripts
- **Coach_Agent**: An AI agent that provides tips, drills, and practice suggestions
- **Judge_Agent**: An AI agent that scores speeches using a strict rubric and provides judge-persona-specific feedback
- **Opponent_Agent**: An AI agent that generates rebuttals, counterarguments, and questions to challenge the student
- **Speechwriter_Agent**: An AI agent that helps outline speeches, generate hooks, and craft closings
- **Flow_Sheet**: A structured representation of a debate round showing Claims, Warrants, Impacts, Drops, Responses, and Extensions
- **Speech_Heatmap**: A visual timeline overlay showing filler words, speaking speed, pauses, and confidence markers
- **Evidence_Coach**: The component that analyzes pasted sources or uploaded PDFs to help create proper evidence tags and warn about weak evidence
- **Practice_Ladder**: A gamified progression system with daily streaks and skill badges
- **Format_Mode**: A configuration that enforces timing rules and rubric criteria specific to a debate/speech format (PF, LD, Extemp, OO, DI, Congress)
- **Rubric**: A structured scoring guide with dimensions: Structure, Clarity, Evidence, Delivery, and Rebuttal Readiness
- **Consent_Manager**: The component responsible for managing user consent for audio storage and data handling
- **Export_Module**: The component that generates downloadable PDF reports or shareable feedback links
- **Accessibility_Mode**: A progressive practice mode designed for speech anxiety, moving from text-only to audio-only to live delivery
- **PII**: Personally Identifiable Information

## Requirements

### Requirement 1: Real-Time Speech Capture

**User Story:** As a Student, I want to record my speech in real time from my browser or mobile device, so that the platform can analyze my delivery.

#### Acceptance Criteria

1. WHEN the Student presses the record button, THE Speech_Capture_Module SHALL begin capturing audio from the device microphone within 500 milliseconds.
2. WHILE the Student is recording, THE Speech_Capture_Module SHALL display a live timer showing elapsed time in minutes and seconds.
3. WHEN the active Format_Mode defines a time limit, THE Speech_Capture_Module SHALL display a countdown timer and emit a visual and audible warning at 30 seconds remaining.
4. WHEN the time limit expires, THE Speech_Capture_Module SHALL stop recording automatically and notify the Student that time has ended.
5. WHEN the Student presses the stop button before the time limit, THE Speech_Capture_Module SHALL stop recording and proceed to transcription.
6. IF the device microphone is unavailable or permission is denied, THEN THE Speech_Capture_Module SHALL display a descriptive error message explaining how to grant microphone access.

### Requirement 2: Speech-to-Transcript Conversion

**User Story:** As a Student, I want my recorded speech converted to a text transcript, so that the platform can score and analyze my content.

#### Acceptance Criteria

1. WHEN a recording is completed, THE Transcription_Engine SHALL convert the audio to a text transcript with word-level timestamps.
2. WHILE a recording is in progress and streaming transcription is supported, THE Transcription_Engine SHALL display partial transcript results in real time.
3. THE Transcription_Engine SHALL produce transcripts with a word error rate of no more than 10% for clear English speech.
4. WHEN transcription completes, THE Transcription_Engine SHALL store the transcript associated with the Student session.
5. IF the audio quality is too low to produce a reliable transcript, THEN THE Transcription_Engine SHALL notify the Student and suggest improving microphone placement or reducing background noise.

### Requirement 3: Rubric-Based Scoring

**User Story:** As a Student, I want my speech scored against a structured rubric, so that I understand my strengths and areas for improvement.

#### Acceptance Criteria

1. WHEN a transcript is available, THE Scoring_Engine SHALL evaluate the transcript against the active Rubric dimensions: Structure, Clarity, Evidence, Delivery, and Rebuttal Readiness.
2. THE Scoring_Engine SHALL produce a numeric score from 1 to 10 for each Rubric dimension.
3. THE Scoring_Engine SHALL produce a brief textual justification for each dimension score.
4. WHEN the same transcript is scored multiple times, THE Scoring_Engine SHALL produce scores that vary by no more than 1 point per dimension across evaluations (calibration consistency).
5. WHEN a Format_Mode is active, THE Scoring_Engine SHALL apply the rubric weights and criteria specific to that Format_Mode.

### Requirement 4: Timestamped Actionable Feedback

**User Story:** As a Student, I want feedback tied to specific moments in my speech, so that I know exactly where to improve.

#### Acceptance Criteria

1. WHEN scoring is complete, THE Feedback_Generator SHALL produce at least three actionable feedback items linked to specific transcript timestamps.
2. THE Feedback_Generator SHALL include the timestamp, the relevant transcript excerpt, and a concrete suggestion for improvement in each feedback item.
3. THE Feedback_Generator SHALL categorize each feedback item by the Rubric dimension it relates to.
4. WHEN the Student views feedback, THE Feedback_Generator SHALL display feedback items in chronological order by timestamp.

### Requirement 5: Format Modes

**User Story:** As a Student, I want to select a debate or speech format from the full NSDA event catalog, so that timing rules and scoring criteria match my event.

#### Acceptance Criteria

1. THE NovaOrator SHALL present all Format_Modes in a dropdown selector organized into three categories:
   - **Debate events:** Public Forum (PF), Lincoln-Douglas (LD), Congressional Debate (Congress), Big Questions (BQ), Policy (CX), World Schools Debate (WSD)
   - **Speech events (Commentary & Original):** Extemporaneous Commentary (EXC), Declamation (DEC), Expository (EXP), Impromptu (IMP), Informative Speaking (INF), International Extemporaneous Speaking (IX), Mixed Extemporaneous Speaking (MX), Original Oratory (OO), Original Spoken Word Poetry (SW), Pro Con Challenge (PCC), United States Extemporaneous Speaking (USX)
   - **Speech events (Interpretation):** Dramatic Interpretation (DI), Duo Interpretation (DUO), Humorous Interpretation (HI), Poetry (POE), Program Oral Interpretation (POI), Prose (PRO), Storytelling (STO)
2. THE NovaOrator SHALL enable the following Format_Modes for MVP: Original Oratory (OO), International Extemporaneous Speaking (IX), United States Extemporaneous Speaking (USX), Mixed Extemporaneous Speaking (MX), and Extemporaneous Commentary (EXC).
3. THE NovaOrator SHALL display all remaining Format_Modes in the dropdown as disabled with a "Coming Soon" label, so that Students can see the full catalog but cannot select unsupported modes.
4. WHEN the Student selects an enabled Format_Mode, THE NovaOrator SHALL enforce the default time limits defined for that format, unless the Student has configured a custom time limit.
5. THE NovaOrator SHALL allow the Student to configure a custom speaking time limit (in minutes) before recording begins, overriding the default Format_Mode time limit.
6. WHEN the Student selects a Format_Mode, THE Scoring_Engine SHALL apply the rubric criteria and weights specific to that format.
7. THE NovaOrator SHALL display the active Format_Mode name and its time constraints (default or custom) before recording begins.

### Requirement 6: Instant Rebuttal Drill

**User Story:** As a Student, I want to practice quick rebuttals under time pressure, so that I can improve my clash and refutation skills.

#### Acceptance Criteria

1. WHEN the Student starts an Instant Rebuttal Drill, THE Opponent_Agent SHALL present a claim or argument for the Student to rebut.
2. THE Speech_Capture_Module SHALL enforce a configurable time limit between 60 and 90 seconds for the rebuttal recording.
3. WHEN the rebuttal recording completes, THE Opponent_Agent SHALL identify and attack one flaw in the Student rebuttal.
4. WHEN the rebuttal recording completes, THE Scoring_Engine SHALL score the rebuttal on Clash, Weighing, and Line-by-Line dimensions.
5. THE Feedback_Generator SHALL provide specific suggestions for strengthening the rebuttal.

### Requirement 7: Flow Sheet Generator

**User Story:** As a Student, I want an auto-generated debate flow from my transcript, so that I can review the logical structure of the round.

#### Acceptance Criteria

1. WHEN a debate transcript is available, THE NovaOrator SHALL generate a Flow_Sheet extracting Claims, Warrants, and Impacts from the transcript.
2. THE Flow_Sheet SHALL identify Drops, Responses, and Extensions present in the transcript.
3. THE Flow_Sheet SHALL organize extracted elements in a columnar layout matching standard debate flow conventions.
4. WHEN the Student reviews the Flow_Sheet, THE NovaOrator SHALL highlight Drops with a distinct visual indicator.

### Requirement 8: Speech Heatmap

**User Story:** As a Student, I want a visual timeline of my speech showing filler words, speed changes, and pauses, so that I can identify delivery patterns.

#### Acceptance Criteria

1. WHEN a transcript with timestamps is available, THE Speech_Heatmap SHALL display a visual timeline of the entire speech duration.
2. THE Speech_Heatmap SHALL mark filler words (such as "um", "uh", "like", "you know") with their positions on the timeline.
3. THE Speech_Heatmap SHALL display speaking speed variations (words per minute) across the timeline using color gradients.
4. THE Speech_Heatmap SHALL mark pauses longer than 2 seconds on the timeline.
5. THE Speech_Heatmap SHALL display confidence markers derived from vocal steadiness and pacing consistency.

### Requirement 9: Multi-Agent AI Coaching

**User Story:** As a Student, I want access to specialized AI agents for coaching, judging, opposing, and speechwriting, so that I get targeted help for each aspect of debate preparation.

#### Acceptance Criteria

1. WHEN the Student requests coaching, THE Coach_Agent SHALL provide practice tips and drill suggestions relevant to the active Format_Mode.
2. WHEN the Student requests judging, THE Judge_Agent SHALL score the speech using the active Rubric and provide feedback in the selected judge persona style.
3. WHEN the Student requests an opponent interaction, THE Opponent_Agent SHALL generate counterarguments and questions based on the Student transcript.
4. WHEN the Student requests speechwriting help, THE Speechwriter_Agent SHALL help outline the speech and suggest structural improvements.
5. THE NovaOrator SHALL allow the Student to switch between agents within a single session without losing session context.

### Requirement 10: Judge Persona Training

**User Story:** As a Student, I want to receive feedback from different judge personas, so that I can prepare for varied judging styles in competition.

#### Acceptance Criteria

1. THE Judge_Agent SHALL support at least three judge personas: Lay Judge, Flow Judge, and Parent Judge.
2. WHEN the Student selects a judge persona, THE Judge_Agent SHALL adjust feedback style, vocabulary, and scoring emphasis to match that persona.
3. THE Judge_Agent SHALL clearly label which persona is providing the current feedback.

### Requirement 11: Evidence Coach

**User Story:** As a Student, I want help evaluating and tagging my evidence, so that I can build stronger cases with properly cited sources.

#### Acceptance Criteria

1. WHEN the Student pastes text or uploads a PDF source, THE Evidence_Coach SHALL parse the content and extract key claims and data points.
2. THE Evidence_Coach SHALL generate properly formatted evidence tags (author, date, source, claim) for each extracted piece of evidence.
3. THE Evidence_Coach SHALL warn the Student when evidence appears weak, outdated, or from a low-credibility source.
4. IF the uploaded file format is unsupported, THEN THE Evidence_Coach SHALL notify the Student of supported formats (plain text and PDF).

### Requirement 12: Hook and Closing Generator

**User Story:** As a Student, I want generated opening hooks and closings for my speech, so that I can start and end with impact.

#### Acceptance Criteria

1. WHEN the Student provides a speech topic or outline, THE Speechwriter_Agent SHALL generate three distinct opening hook options.
2. WHEN the Student provides a speech topic or outline, THE Speechwriter_Agent SHALL generate two distinct closing options.
3. THE Speechwriter_Agent SHALL label each hook and closing with its rhetorical style (such as anecdote, statistic, question, or call to action).

### Requirement 13: Practice Ladder (Gamification)

**User Story:** As a Student, I want a gamified practice system with streaks and badges, so that I stay motivated to practice regularly.

#### Acceptance Criteria

1. THE Practice_Ladder SHALL track the Student daily practice streak based on completed sessions.
2. WHEN the Student completes a practice session, THE Practice_Ladder SHALL update the streak count and display the current streak.
3. THE Practice_Ladder SHALL award skill badges when the Student reaches defined milestones (such as 7-day streak, first rebuttal drill, or score improvement).
4. WHEN the Student views the Practice_Ladder, THE NovaOrator SHALL display earned badges, current streak, and progress toward the next milestone.

### Requirement 14: Accessibility Mode for Speech Anxiety

**User Story:** As a Student with speech anxiety, I want a progressive practice mode that starts with text and gradually moves to live speaking, so that I can build confidence at my own pace.

#### Acceptance Criteria

1. THE Accessibility_Mode SHALL offer three progressive stages: text-only submission, audio-only recording, and live delivery with full feedback.
2. WHEN the Student is in the text-only stage, THE NovaOrator SHALL accept typed speech text and provide scoring and feedback without requiring audio.
3. WHEN the Student is in the audio-only stage, THE NovaOrator SHALL capture audio without displaying a live timer or countdown to reduce pressure.
4. WHEN the Student completes a stage, THE NovaOrator SHALL suggest progression to the next stage while allowing the Student to remain at the current stage.

### Requirement 15: Non-Native English Speaker Support

**User Story:** As a non-native English speaking Student, I want pronunciation and clarity feedback, so that I can improve my spoken English for debate.

#### Acceptance Criteria

1. WHEN the Student enables non-native speaker support, THE Feedback_Generator SHALL include pronunciation clarity observations linked to specific transcript timestamps.
2. THE Feedback_Generator SHALL suggest alternative phrasing when the transcript contains grammatically unclear constructions.
3. THE Feedback_Generator SHALL distinguish pronunciation feedback from content feedback using separate categories.

### Requirement 16: Privacy and Consent Management

**User Story:** As a Student (or parent/guardian of a minor), I want control over my data and audio recordings, so that my privacy is protected.

#### Acceptance Criteria

1. THE NovaOrator SHALL not store raw audio recordings by default.
2. WHEN the Student opts in to audio storage, THE Consent_Manager SHALL present a consent checkbox and record the Student consent decision with a timestamp.
3. THE NovaOrator SHALL store transcripts and scores by default for the Student session history.
4. THE NovaOrator SHALL not collect or store PII beyond what is required for account creation and session tracking.
5. THE Consent_Manager SHALL allow the Student to revoke audio storage consent at any time, and THE NovaOrator SHALL delete stored audio within 24 hours of revocation.
6. IF the Student is under 13 years of age, THEN THE Consent_Manager SHALL require verifiable parental consent before creating an account.

### Requirement 17: Feedback Report Export

**User Story:** As a Student, I want to download or share my feedback report, so that I can review it offline or share it with my coach.

#### Acceptance Criteria

1. WHEN the Student requests an export, THE Export_Module SHALL generate a PDF report containing scores, timestamped feedback, and the Speech_Heatmap summary.
2. WHEN the Student requests a shareable link, THE Export_Module SHALL generate a unique URL that provides read-only access to the feedback report.
3. THE Export_Module SHALL include the Format_Mode, date, and session identifier in the exported report.
4. THE shareable link SHALL expire after 30 days by default.

### Requirement 18: Transcript and Score Storage

**User Story:** As a Student, I want my past transcripts and scores saved, so that I can track my improvement over time.

#### Acceptance Criteria

1. THE NovaOrator SHALL persist transcripts and associated scores for each Student session.
2. WHEN the Student views session history, THE NovaOrator SHALL display sessions in reverse chronological order with Format_Mode, date, and overall score.
3. THE NovaOrator SHALL allow the Student to delete individual session records.
4. WHEN a session record is deleted, THE NovaOrator SHALL remove the transcript, scores, and any associated stored audio for that session.

### Requirement 19: Transcript Serialization and Parsing

**User Story:** As a developer, I want transcripts to be reliably serialized and parsed, so that transcript data remains consistent across storage and retrieval.

#### Acceptance Criteria

1. THE Transcription_Engine SHALL serialize transcript objects (including word-level timestamps and metadata) into a defined JSON format.
2. WHEN a serialized transcript is loaded, THE Transcription_Engine SHALL parse the JSON back into a transcript object.
3. THE Transcription_Engine SHALL format transcript objects into human-readable plain text with timestamp annotations.
4. FOR ALL valid transcript objects, serializing to JSON then parsing back SHALL produce an equivalent transcript object (round-trip property).
