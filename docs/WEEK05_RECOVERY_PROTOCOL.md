# Week 5 recovery protocol

Preserve the original run at 8ea0470. Treat every previously seen question as regression material. New engineering examples in data/week05_recovery exercise several wording changes and adverse cases with their own labels. The author of the code also wrote those examples. They are development only.

Compare the frozen candidate to a contextual fallback on identical BM25 top-three chunks and all indexed gold chunks. Use the original 256-token window. Compare raw QA margins 3 and 6 on the new development questions only. Reject any setting with unsupported acceptance over 5% or accepted answers missing evidence. Maximize grounded count, then prefer the higher margin. Preserve strict conflict rejection and validate binary propositions separately. Freeze before replaying exposed sets. Report exact source phrases, binary polarity, Wilson intervals, retrieval and timing separately. An independent reviewer must supply new, sequestered families before release.
