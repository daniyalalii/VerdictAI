# Present verdicts before supporting details

**Status** Accepted for implementation. Browser visual review is pending.

**Context** The initial interface put the profile, form, timeline, history and verdict on a single long page. Students need to start a run quickly and see exactly what led to a verdict.

**Options** Keep a dense single dashboard, use a step-by-step wizard, or divide the workspace by task and keep the active run next to its form.

**Decision** Use Evaluate, Profile, History and Metrics views. Keep Discover and Validate in Evaluate, with agent activity and results adjacent. Show the verdict, stability, score and confidence first. Keep the six dimensions, cited sources and sensitivity details available below them.

**Reasoning** Students can revisit one research task without traversing unrelated forms. Text labels distinguish verdict states independently of colour. Evidence links stay connected to the dimension that used them. On a small screen the columns stack.

**References** PatternFly informed the task and card layout, Carbon informed the verdict-first hierarchy, and GOV.UK informed non-interactive status labels. [PatternFly dashboards](https://www.patternfly.org/patterns/dashboard/) [Carbon dashboard guidance](https://carbondesignsystem.com/data-visualization/dashboards/) [GOV.UK status tags](https://design-system.service.gov.uk/components/tag/)

**Consequences** Form and result interactions stay visible in React-free browser code. A deployed visual review and screenshots are still required.

**AI use** Codex researched the patterns and implemented the native HTML, CSS and JavaScript design. Student review is pending.
