"""Helpers that load the daily behaviour CSV files and compute dashboard metrics."""

import os

import pandas as pd

from config import DATA_DIR


def extract_date(filename):
    """Parse the date from a frame-level log name such as ``24_7_1.csv``."""
    parts = filename.split("_")
    try:
        return pd.to_datetime(f"20{parts[0]}-{parts[1]}-{parts[2].split('.')[0]}")
    except Exception:
        print(f"Unexpected file format: {filename}")
        return pd.NaT


def generate_date_range(start_date, end_date):
    date_range = pd.date_range(start=start_date, end=end_date)
    return [date.strftime("%Y-%m-%d") for date in date_range]


def load_behavior_data(date_range):
    """Concatenate the daily CSV files (``YYYY-MM-DD.csv``) for the given dates."""
    data_list = []
    for date_str in date_range:
        file_path = os.path.join(DATA_DIR, f"{date_str}.csv")
        if os.path.exists(file_path):
            data_list.append(pd.read_csv(file_path))

    if data_list:
        return pd.concat(data_list, ignore_index=True)
    else:
        return None


def calculate_feeding_frequency(data, time_period="D"):
    """Count feeding events (intervals with eating time > 0) per cow per period."""
    # Ensure 'Eating Time (min)' is numeric
    data["Eating Time (min)"] = pd.to_numeric(data["Eating Time (min)"], errors="coerce")

    # Define a feeding event: Eating time > 0
    data["Feeding Event"] = data["Eating Time (min)"] > 0

    # Convert 'Date' column to datetime if it's not already
    data["Date"] = pd.to_datetime(data["Date"])

    # Group by Cow ID and the specified time period (e.g., daily 'D', hourly 'H')
    feeding_frequency = (
        data.groupby([data["Cow ID"], data["Date"].dt.to_period(time_period)])["Feeding Event"]
        .sum()
        .reset_index()
    )

    # Rename the column for clarity
    feeding_frequency.columns = ["Cow ID", "Period", "Feeding Frequency"]

    return feeding_frequency


def load_data_and_calculate_feeding_frequency(date_range, time_period="D"):
    """Load the behaviour data for ``date_range`` and calculate feeding frequency."""
    combined_data = load_behavior_data(date_range)

    if combined_data is None:
        print("No data found for the provided date range.")
        return None

    return calculate_feeding_frequency(combined_data, time_period)


def filter_cows(data, period):
    """Group cows whose lying / eating / standing time is outside the normal range."""
    data.columns = data.columns.str.strip()

    # Group by 'Cow ID' and sum the time spent in different behaviors over the selected period
    grouped_data = data.groupby("Cow ID").agg(
        {
            "Lying Time (min)": "sum",
            "Eating Time (min)": "sum",
            "Standing Time (min)": "sum",
        }
    )

    # Convert the summed times into hours
    grouped_data["Lying Time (hours)"] = grouped_data["Lying Time (min)"] / 60
    grouped_data["Eating Time (hours)"] = grouped_data["Eating Time (min)"] / 60
    grouped_data["Standing Time (hours)"] = grouped_data["Standing Time (min)"] / 60

    # Merge back the original data with all behaviors intact
    all_cows_data = data.groupby("Cow ID").first().reset_index()

    # Filtering logic for different behavior conditions based on the selected period
    if period == "daily":
        # Daily filter thresholds
        eating_less_than_3 = grouped_data[grouped_data["Eating Time (hours)"] < 5]
        eating_more_than_6 = grouped_data[grouped_data["Eating Time (hours)"] > 6]
        lying_less_than_8 = grouped_data[grouped_data["Lying Time (hours)"] < 8]
        lying_more_than_12 = grouped_data[grouped_data["Lying Time (hours)"] > 12]
        standing_less_than_4 = grouped_data[grouped_data["Standing Time (hours)"] < 4]
        standing_more_than_8 = grouped_data[grouped_data["Standing Time (hours)"] > 8]
    elif period == "weekly":
        # Weekly filter thresholds (times 7 days)
        lying_less_than_8 = grouped_data[grouped_data["Lying Time (hours)"] < (8 * 7)]
        lying_more_than_12 = grouped_data[grouped_data["Lying Time (hours)"] > (12 * 7)]
        eating_less_than_3 = grouped_data[grouped_data["Eating Time (hours)"] < (3 * 7)]
        eating_more_than_6 = grouped_data[grouped_data["Eating Time (hours)"] > (6 * 7)]
        standing_less_than_4 = grouped_data[grouped_data["Standing Time (hours)"] < (4 * 7)]
        standing_more_than_8 = grouped_data[grouped_data["Standing Time (hours)"] > (8 * 7)]
    elif period == "monthly":
        # Monthly filter thresholds (approx 30 days)
        lying_less_than_8 = grouped_data[grouped_data["Lying Time (hours)"] < (8 * 30)]
        lying_more_than_12 = grouped_data[grouped_data["Lying Time (hours)"] > (12 * 30)]
        eating_less_than_3 = grouped_data[grouped_data["Eating Time (hours)"] < (3 * 30)]
        eating_more_than_6 = grouped_data[grouped_data["Eating Time (hours)"] > (6 * 30)]
        standing_less_than_4 = grouped_data[grouped_data["Standing Time (hours)"] < (4 * 30)]
        standing_more_than_8 = grouped_data[grouped_data["Standing Time (hours)"] > (8 * 30)]

    # Join the filtered data with the original all_cows_data based on Cow ID
    def join_filtered_data(filtered_group):
        return all_cows_data[all_cows_data["Cow ID"].isin(filtered_group.index)]

    # Apply the join for each condition and return the entire cow data
    filtered_results = {
        "lying_less_than_8": join_filtered_data(lying_less_than_8),
        "lying_more_than_12": join_filtered_data(lying_more_than_12),
        "eating_less_than_3": join_filtered_data(eating_less_than_3),
        "eating_more_than_6": join_filtered_data(eating_more_than_6),
        "standing_less_than_4": join_filtered_data(standing_less_than_4),
        "standing_more_than_8": join_filtered_data(standing_more_than_8),
    }

    # Return all filtered groups with full cow data
    return filtered_results
