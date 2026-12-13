# Flight Decision Agent presentation script

## Slide 1 · Flight Decision Agent

> Today I’ll present our Flight Decision Agent. When a flight approaches an airport in bad weather, should it try to land, hold, or divert? We’ll work through one Boston replay and then look at what the evaluation tells us.

## Slide 2 · The agent recommends holding at Boston

> Start with a flight approaching Boston Logan on February 7, 2026, at 17:30 UTC.
>
> Boston is below the strict simulator’s approach minimums. With 60 minutes of holding fuel, the agent recommends holding for 15 minutes and reassessing. Nantucket is the diversion alternate.
>
> I’ll show how it reached that decision, then change the holding fuel at the end.

*Nantucket is pronounced nan-TUCK-it.*

## Slide 3 · The agent, its world, and its actions

> The agent recommends the next action using the information available at that moment. We collected public historical weather data. METAR tells us what was observed at the airport. TAF gives us the airport forecast, and pilot reports provide evidence about nearby hazards. We also give the agent the aircraft’s fuel budget and airport data.
>
> The agent can approach, hold, or divert. A hold lasts 15 minutes, and then the agent reassesses.
>
> It can hold again if it has enough fuel, or it can divert if the situation changes.

## Slide 4 · How each action changes the state

> This expression gives the probability of the next state, given the current state and the action we take.
>
> If we hold, we use 15 minutes of holding fuel, and the weather model estimates what conditions might look like at the next decision.
>
> If we approach, we might land or have to go around.
>
> If we divert, the outcome depends on whether the selected alternate is usable on arrival. The planner compares these possible outcomes before recommending the first move.

## Slide 5 · How the models run in a flight decision

> We start with the available reports and check which airports qualify as alternates. The weather HMM forecasts conditions for each candidate, the Bayesian network estimates approach risk, and A-star uses that risk and travel time to pick a diversion route.
>
> Then we forecast the destination. The below-minimums duration model feeds the HMM when active. The Bayesian network estimates missed-approach risk, and the freezing-precipitation model adjusts landing probabilities if a freezing spell is underway.
>
> The rulebook checks which actions are allowed. Expectimax compares those actions using the forecast, landing probabilities, and diversion route. If we ask JEV, its second opinion comes after our agent makes its recommendation.

## Slide 6 · From indexed reports to a knowledge graph

> First, we reconstruct what the agent could have known at 17:30. We group the reports by airport and sort them by timestamp. A binary search gives us the latest report available at the decision time. Here, that’s the 17:24 METAR. The 17:42 report comes later, so we can use it to check what happened afterward.
>
> Then we turn the selected reports into facts in the knowledge graph. Boston had an observed visibility of a quarter mile, and that fact points back to the 17:24 METAR. This gives us a way to trace the decision back to its evidence.

## Slide 7 · Rules decide what is allowed

> We use two kinds of rules. One checks which actions are allowed at Boston. The other uses first-order logic to ask which airports qualify as alternates.
>
> In this rule, a is the candidate airport and d is the destination. The candidate must be a different airport, have a long enough runway, be within the aircraft’s diversion range, meet the forecast weather minimums, and pass the severe-hazard check. All of those conditions must hold for the same airport.

## Slide 8 · Why Nantucket qualifies

> The query returned eight suitable airports. Let’s look at the proof for Nantucket. Its runway is 6,303 feet, above our 6,000-foot requirement. It’s 79 nautical miles from Boston, within the modeled range of 225 nautical miles. Its forecast ceiling of 2,500 feet and visibility of 2 statute miles meet the alternate thresholds. And the graph had no matching severe-hazard report for Nantucket at the time. Those facts let us derive SuitableAlternate for KACK.

## Slide 9 · Four local models, plus optional JEV

> The two core models answer different questions. The weather HMM forecasts conditions at the airport, and the Bayesian network estimates the chance of a missed approach. Two supporting models estimate how long weather stays below minimums and how long freezing precipitation persists.
>
> We can also ask JEV for an independent second opinion. The agent uses its local predictions in expectimax to compare the actions the rulebook permits.

## Slide 10 · A* selected Nantucket

> Once we know which airports qualify, we use A-star to search for a diversion route. It ranks each branch using the cost so far plus a heuristic estimate of the remaining cost. Manchester appears as a possible first leg in the search graph. Its forecast visibility failed the alternate rule, so it could only serve as a waypoint. The direct flight to Nantucket takes 15.8 minutes in the model. The estimated landing risk adds a 3.2-minute penalty to the search score, bringing it to 19.0. That was the lowest-cost complete route the search found.

## Slide 11 · The weather model looks ahead in 15-minute steps

> The weather model gives us a probability distribution at each future step. It also accounts for how long the current weather has lasted. In this case, the estimated probability of being below minimums drops from 72.5 percent now to 23.4 percent an hour later. That gives us a reason to consider holding. We still need to weigh the chance of improvement against the fuel and time it would cost.

## Slide 12 · The Bayesian network estimates approach risk

> The Bayesian network estimates the chance of a missed approach. For example, precipitation informs the estimates of runway contamination and icing, which in turn affect the chance of a missed approach. Combining the available evidence with the weather model gave us an estimate of about 74 percent for Boston at that time. The rulebook separately checks whether the approach is permitted.

## Slide 13 · Maximum expected utility selects the first action

> In this replay, the latest observation put Boston below the simulator’s landing minimums, so the rulebook blocked the immediate approach. That leaves hold and divert. We compare the possible outcomes of each action using risk-adjusted cost. The risk-adjusted cost is $19,086 for holding and $40,456 for diverting. So with 60 minutes of holding fuel available, the agent recommends holding for one 15-minute step and reassessing.

## Slide 14 · What is the next report worth?

> This is the information-gathering question you suggested. We ask how much better our decision could be if we knew the weather category in the next report before committing. That improvement is the value of perfect information.
>
> Across 1,120 test decisions, the information was worth more than $1 in 252 cases. In none of those cases did the information value by itself exceed the modeled cost of waiting. But the fuller analysis favored holding through the next report in 144 cases. A hold gives us a chance to see a new report and gives the weather time to improve. That’s why the main planner can recommend a hold even when the information alone doesn’t justify the wait.

## Slide 15 · JEV chose diversion more often

> We asked JEV version 1.14.0 a structured question about the same historical cases in February and March 2026. Across the 120 cases in this comparison, JEV recommended rerouting 103 times, and our agent diverted 21 times. They agreed on the first move in about 31 percent of cases.
>
> We also asked whether the next report would meet minimums and scored both predictions against the actual report. Our agent had a Brier score of 0.074, compared with 0.158 for JEV. Lower is better. That result is specific to this prediction and this set of cases.

## Slide 16 · What actual flights show about winter weather

> We joined real flight records from the U.S. Bureau of Transportation Statistics to the destination weather reports. We estimated the relationship on earlier months and tested it on later months. Across the five rolling test winters, 18 percent of arrivals were at least 15 minutes late in good flying weather, compared with 36 percent when conditions were below our simulator’s minimums. Adding weather improved the delay prediction only modestly.
>
> Across the full BTS study, 12,598 flights landed in reported weather below the CAT I reference limits. That led us to revisit how the simulator models airport availability.

## Slide 17 · The result depends on the simulator assumptions

> The traffic-informed replay used the same rules for the agent and the goal-based baseline. The results shown come from a second scoring after we changed the missed-approach fuel rule and how the simulator handles gaps in real traffic. The first scoring advantage came entirely from seven baseline fuel emergencies. We measured regret, which is the extra cost compared with a policy that could see the future. Our agent’s mean regret was $681, compared with $967 for the baseline. That’s a difference of $286 per case.
>
> In the 792 observed-traffic cases, the average gap was $212, with a 95 percent interval from minus $93 to $572. The size of the advantage remains uncertain on that subset.

## Slide 18 · Less holding fuel changes the decision

*Switch back to [Streamlit](http://127.0.0.1:8501/) on the same Boston scenario. Use the **strict** simulator, set the holding fuel to **15 minutes** and click **Analyze flight**.*

> I’ll finish by changing one input. At 60 minutes of holding fuel, the agent recommends waiting. I’ll reduce it to 15 minutes and rerun the same weather scenario. Now it recommends diverting to Nantucket. The weather evidence stays the same. With one holding step left, the risk-adjusted cost of holding rises from $19,086 to $43,080. The diversion cost rounds to $40,456 in both runs.
