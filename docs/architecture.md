# Architecture

HEART is a Python command-line batch application. It has no network listener, database, external service, or runtime package dependency.

1. data.py reads UTF-8 CSV files, parses ISO dates and numeric demand, rejects duplicate date/resource pairs, and verifies at least two consecutive daily points per resource.
2. models.py exposes naive, moving-average, linear-trend, and seasonal-naive methods. It also calculates MAE, RMSE, and WAPE, and evaluates models with expanding-window one-step-ahead backtesting.
3. forecast.py groups each resource's observations, performs optional baseline selection, and generates daily dates and predictions.
4. planning.py optionally calculates estimated required capacity and the difference from supplied current capacity.
5. cli.py serializes a versioned JSON result to stdout or atomically replaces a selected output file.

The code keeps data loading, statistical baselines, orchestration, capacity arithmetic, and command-line behavior separate so they can be tested independently. All forecasts are deterministic for identical input and options.
