"""Sequence length statistics per scenario.

Usage:
    python scripts/scenario_metrics.py outputs/sceneries/2060/1/ [--output-csv FILE] [--output-json FILE]
"""

import json
import os
import statistics
from pathlib import Path
from typing import Dict, List, Any


def load_scenario(file_path: str) -> List[Dict[str, Any]]:
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def get_sequence_lengths(scenario_data: List[Dict[str, Any]]) -> List[int]:
    lengths = []
    for entry in scenario_data:
        if 'events' in entry:
            for sequence in entry['events']:
                lengths.append(len(sequence))
    return lengths


def calculate_metrics(sequence_lengths: List[int]) -> Dict[str, Any]:
    if not sequence_lengths:
        return {
            'num_sequences': 0,
            'min_length': None,
            'max_length': None,
            'mean_length': None,
            'std_length': None
        }

    num_sequences = len(sequence_lengths)
    min_length = min(sequence_lengths)
    max_length = max(sequence_lengths)
    mean_length = statistics.mean(sequence_lengths)

    if num_sequences > 1:
        std_length = statistics.stdev(sequence_lengths)
    else:
        std_length = 0.0

    return {
        'num_sequences': num_sequences,
        'min_length': min_length,
        'max_length': max_length,
        'mean_length': round(mean_length, 4),
        'std_length': round(std_length, 4)
    }


def process_directory(directory_path: str, file_extension: str = '.json', activity_only: bool = False) -> Dict[str, Dict[str, Any]]:
    results = {}
    directory = Path(directory_path)

    if not directory.exists():
        raise FileNotFoundError(f"Directory not found: {directory_path}")

    if activity_only:
        zero_file = directory / '0-zero.json'
        if zero_file.exists():
            try:
                scenario_data = load_scenario(str(zero_file))
                sequence_lengths = get_sequence_lengths(scenario_data)
                metrics = calculate_metrics(sequence_lengths)
                results['0-zero.json'] = metrics
                print("Processed: 0-zero.json")
            except Exception as e:
                print(f"Error processing 0-zero.json: {e}")
                results['0-zero.json'] = {'error': str(e)}
        else:
            print(f"0-zero.json not found in {directory_path}")
        return results

    scenario_files = sorted(
        directory.glob(f'*{file_extension}'),
        key=lambda x: int(x.name.split('-')[0]) if x.name.split('-')[0].isdigit() else float('inf')
    )

    if not scenario_files:
        print(f"No {file_extension} file found in {directory_path}")
        return results

    for file_path in scenario_files:
        try:
            scenario_data = load_scenario(str(file_path))
            sequence_lengths = get_sequence_lengths(scenario_data)
            metrics = calculate_metrics(sequence_lengths)
            results[file_path.name] = metrics
            print(f"Processed: {file_path.name}")
        except Exception as e:
            print(f"Error processing {file_path.name}: {e}")
            results[file_path.name] = {'error': str(e)}

    return results


def print_metrics_report(results: Dict[str, Dict[str, Any]], activity_only: bool = False) -> None:
    def print_one(metrics):
        print(f"  Sequences:        {metrics['num_sequences']}")
        print(f"  Shortest:         {metrics['min_length']}")
        print(f"  Longest:          {metrics['max_length']}")
        print(f"  Mean length:      {metrics['mean_length']}")
        print(f"  Std of length:    {metrics['std_length']}")

    if activity_only:
        print("\n" + "=" * 80)
        print("ACTIVITY METRICS")
        print("=" * 80)

        metrics = results.get('0-zero.json')
        if metrics is None:
            print("\n0-zero.json not found in the directory.")
        elif 'error' in metrics:
            print(f"\nError: {metrics['error']}")
        else:
            print("\nActivity")
            print("-" * 40)
            print_one(metrics)
    else:
        print("\n" + "=" * 80)
        print("SCENARIO METRICS")
        print("=" * 80)

        for filename, metrics in results.items():
            print(f"\nFile: {filename}")
            print("-" * 40)
            if 'error' in metrics:
                print(f"  Error: {metrics['error']}")
            else:
                print_one(metrics)

    print("\n" + "=" * 80)


def save_metrics_to_csv(results: Dict[str, Dict[str, Any]], output_path: str) -> None:
    import csv

    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'file',
            'num_sequences',
            'min_length',
            'max_length',
            'mean_length',
            'std_length'
        ])

        for filename, metrics in results.items():
            if 'error' not in metrics:
                writer.writerow([
                    filename,
                    metrics['num_sequences'],
                    metrics['min_length'],
                    metrics['max_length'],
                    metrics['mean_length'],
                    metrics['std_length']
                ])

    print(f"\nMetrics saved to: {output_path}")


def save_metrics_to_json(results: Dict[str, Dict[str, Any]], output_path: str) -> None:
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"Metrics saved to: {output_path}")


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description='Sequence length statistics per scenario.'
    )
    parser.add_argument(
        'directory',
        type=str,
        help='Directory with the scenario JSON files (e.g. outputs/sceneries/2060/1/)'
    )
    parser.add_argument('--output-csv', type=str, default=None, help='Write the metrics to this CSV file')
    parser.add_argument('--output-json', type=str, default=None, help='Write the metrics to this JSON file')
    parser.add_argument(
        '--activity-only',
        action='store_true',
        help='Only report 0-zero.json (the unsimplified activity data)'
    )

    args = parser.parse_args()

    print(f"\nProcessing {'activity' if args.activity_only else 'scenarios'} in: {args.directory}\n")
    results = process_directory(args.directory, activity_only=args.activity_only)

    print_metrics_report(results, activity_only=args.activity_only)

    if args.activity_only:
        activity_results = {'activity': results.get('0-zero.json', {'error': 'file not found'})}
        if args.output_csv:
            save_metrics_to_csv(activity_results, args.output_csv)
        if args.output_json:
            save_metrics_to_json(activity_results, args.output_json)
    else:
        if args.output_csv:
            save_metrics_to_csv(results, args.output_csv)
        if args.output_json:
            save_metrics_to_json(results, args.output_json)

    return results


if __name__ == '__main__':
    main()
