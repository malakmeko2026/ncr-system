def calculate_stage_performance(planned_days, actual_days):
    if actual_days < planned_days:
        saved_days = planned_days - actual_days
        return {
            'performance': 'EXCELLENT',
            'saved_days': saved_days,
            'delay_days': 0,
            'efficiency': round((planned_days / actual_days) * 100, 2)
        }
    elif actual_days == planned_days:
        return {
            'performance': 'GOOD',
            'saved_days': 0,
            'delay_days': 0,
            'efficiency': 100
        }
    else:
        delay_days = actual_days - planned_days
        return {
            'performance': 'DELAYED',
            'saved_days': 0,
            'delay_days': delay_days,
            'efficiency': round((planned_days / actual_days) * 100, 2)
        }


def calculate_cumulative_stage_performance(cumulative_planned, cumulative_actual):
    if cumulative_actual < cumulative_planned:
        saved_days = cumulative_planned - cumulative_actual
        return {
            'performance': 'EXCELLENT',
            'saved_days': saved_days,
            'delay_days': 0,
            'efficiency': round((cumulative_planned / cumulative_actual) * 100, 2)
        }
    elif cumulative_actual == cumulative_planned:
        return {
            'performance': 'GOOD',
            'saved_days': 0,
            'delay_days': 0,
            'efficiency': 100
        }
    else:
        delay_days = cumulative_actual - cumulative_planned
        return {
            'performance': 'DELAYED',
            'saved_days': 0,
            'delay_days': delay_days,
            'efficiency': round((cumulative_planned / cumulative_actual) * 100, 2)
        }


def calculate_ncr_summary(total_planned, total_actual):
    if total_actual < total_planned:
        return {
            'status': 'Excellent Performance',
            'saved_days': total_planned - total_actual,
            'delay_days': 0
        }
    elif total_actual == total_planned:
        return {
            'status': 'Good Performance',
            'saved_days': 0,
            'delay_days': 0
        }
    else:
        return {
            'status': 'Delayed',
            'saved_days': 0,
            'delay_days': total_actual - total_planned
        }
