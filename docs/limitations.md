# Modeling limitations and intended use

HEART supplies transparent statistical baselines. It does not train a neural network, infer causal relationships, or guarantee forecast accuracy. The auto option selects the lowest-MAE candidate on a small recent expanding-window holdout; that result may not generalize when demand shifts or the holdout is not representative.

Backtesting reports MAE and RMSE as error magnitudes, mean error as signed forecast bias (positive means overforecasting; negative means underforecasting), and WAPE as a percentage when actual demand has a non-zero sum. These values describe only the selected historical holdout. They are not guarantees of future performance.

The data contract assumes equally spaced daily observations and rejects gaps. The package does not impute missing data, detect outliers, adjust for holidays, model external drivers, or generate statistical prediction intervals. Linear trends can extrapolate poorly. Moving averages can lag abrupt changes. Seasonal-naive forecasts assume the most recent pattern repeats. Capacity planning uses the maximum point forecast and a user-supplied utilization target and safety factor; it does not account for staffing ratios, skill mix, service-level requirements, constraints, or policy.

Use the output as one input to local operational review. Compare it with domain knowledge and current service conditions, monitor forecast errors, and revise assumptions. Do not use HEART for diagnosis, patient triage, treatment decisions, or patient-level predictions.
