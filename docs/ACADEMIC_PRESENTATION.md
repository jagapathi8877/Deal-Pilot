# Godavari Events academic demonstration

Use the original implementation PDF alongside Owner Desk. The finalized problem statement and abstract remain in their original PDFs. The implementation uses the photo of section 9.1 as its stack boundary. The diagram on page 8 distinguishes the five MVP agents in gold from the advanced specialists.

| Presentation material | Source pages | How to present it |
|---|---|---|
| Problem, abstract, objectives | 3–5 | Use the original wording and distinguish proposed business benefits from measurements. |
| Business ownership | 5–6 | The planner controls catalogue, permissions and margins. |
| Interfaces and ten-agent architecture | 7–10 | Show the independent customer bot, allowlisted owner bot and authenticated desk. |
| Lead, venue and pricing examples | 12–24 | Quote for 500 guests, then test a change to 700. Show the private calculation only in the owner view. |
| Event recovery, vendor comparison and monitoring | 22–27 | Compare available decorators at ₹35,000 and ₹40,000. The ₹32,000 response is unavailable. Show the four recovery scenarios. |
| Kadiyam family conversation | 28–34 | Select each of ten stages in the PDF demo. Read the actual saved responses and compare the two quotation versions. |
| Business overview | 36–38 | The PDF demo shows 186 enquiries, 18 confirmed bookings, ₹42.8 lakh contracted value and ₹10.5 lakh contribution. The signed-in overview computes its figures from SQL. |
| Architecture, permissions, event lifecycle | 39–70 | Trace a request through FastAPI, LangGraph and SQL. Show why a quote acceptance still needs resource checks, manager approval, and verified payment. |
| Roadmap and evaluation | 70–78 | Six weeks for the five-agent academic stage, sixteen weeks for the proposed pilot. Report measured tests separately from the published targets. |
| Commercial assumptions | 78–80 | 30 Starter × ₹1,499 + 20 Professional × ₹3,999 + 5 Enterprise × ₹9,999 = ₹1,74,945 monthly. Expenses ₹62,500, illustrative surplus ₹1,12,445. Pilot validation requires 3–5 local interviews. |
| Differentiation and future work | 80–81 | Present the seven propositions and the future roadmap as proposals. |
| Viva | 82–85 | Use all seventeen questions and answers in their original order, followed by the eight technology questions. |
| MVP acceptance | 85–86 | Show the fifteen-item checklist against the evidence ledger in PROJECT_STATE.md. |
| Closing pitch | 87–90 | Use the full original pitch on page 87 and final master specification on pages 88–89. |

## Demonstration narration

1. The Kadiyam family asks for 500 guests within ₹5 lakh. The date and city are known. The agent asks for the missing service preferences.
2. Morampudi Convention Hall and Bommuru Grand Hall meet the requirements. Korukonda is unavailable, Dowleswaram is too small and Kolamuru is outdoors.
3. The customer receives the ₹4.50 lakh offer. The owner sees ₹3.50 lakh in direct costs, ₹1 lakh estimated contribution and a 22.22% margin.
4. At 700 guests the 600-seat venue is infeasible. At Bommuru the unchanged scope costs ₹4.35 lakh. The minimum selling price rounded upward to a rupee is ₹5,11,765.
5. Keeping catering unchanged and offering the simpler mandapam reduces cost to ₹4.25 lakh. At ₹5 lakh the contribution is ₹75,000 and the margin is exactly 15%.
6. The requested ₹4.85 lakh gives 12.37% margin. A versioned manager decision is necessary. A visit proposal waits for the customer's confirmation.
7. Show the stored acceptance, pending booking, and the separate positive reservation race in the QA business. The synthetic payment evidence and local calendar fixture remain identifiable.
8. Close with the PDF's printed pitch and the live acceptance evidence. Real supplier and customer commitments require authorized data.
