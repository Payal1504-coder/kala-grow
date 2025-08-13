# Part of Odoo. See LICENSE file for full copyright and licensing details.
import itertools
from pytz import timezone, utc

from collections import defaultdict
from datetime import date, datetime
from dateutil.relativedelta import relativedelta

from odoo import _, api, models, fields
from odoo.exceptions import ValidationError
from odoo.tools.intervals import Intervals
from odoo.tools.intervals import _boundaries

def _naive_utc(dt):
    return dt.astimezone(utc).replace(tzinfo=None)

def _midnight(date):
    return datetime.combine(date, datetime.min.time())

def _replace_interval_records(intervals, records):
    return Intervals((start, end, records) for (start, end, _) in intervals)

def _record_overlap_intervals(interval_sets):
    boundaries = sorted(_boundaries(itertools.chain(*interval_sets), 'start', 'stop'))
    counts = {}
    interval_vals = []
    ids = set()
    for (time, flag, records) in boundaries:
        for record in records:
            if (
                new_count := counts.get(record.id, 0) + {'start': 1, 'stop': -1}[flag]
            ):
                counts[record.id] = new_count
            else:
                del counts[record.id]
        new_ids = set(counts.keys())
        if ids != new_ids:
            if ids:
                interval_vals.append((start, time, records.browse(ids)))
            if new_ids:
                start = time
        ids = set(new_ids)
    return Intervals(interval_vals, keep_distinct=True)

def _last_hours_as_intervals(starting_intervals, hours, records=set()):
    last_hours_intervals = []
    for (start, stop, _) in reversed(starting_intervals):
        duration = (stop - start).seconds / 3600
        if hours >= duration:
            last_hours_intervals.append((start, stop, records))
            hours -= duration
        elif hours > 0:
            last_hours_intervals.append((stop - relativedelta(hours=hours), stop, records))
            break
        else:
            break
    return Intervals(last_hours_intervals)


class HrAttendanceOvertimeRule(models.Model):
    _name = 'hr.attendance.overtime.rule'
    _description = "Overtime Rule"

    name = fields.Char(required=True)
    base_off = fields.Selection([
            ('quantity', "Quantity"),
            ('timing', "Timing"),
        ],
        string="Based Off",
        required=True,
        default='quantity',
        help="Controls how what counts as overtime is determined",
    )

    timing_type = fields.Selection([
        ('work_days', "On any working day"),
        ('non_work_days', "On any non-working day"),
        #('employee', "Outside the employee's working schedule"),
        ('schedule', "Outside of a custom schedule"),
    ])
    timing_start = fields.Float(required=True, default=0) # TODO hour logic, add constraints...
    timing_stop = fields.Float(required=True, default=24)
    working_hours_from_contract = fields.Boolean(default=True) # TODO string=

    working_hours = fields.Float(string="Usual work hours")
    resource_calendar_id = fields.Many2one('resource.calendar')

    quantity_period = fields.Selection([('day', 'Daily'), ('week', 'Weekly')], default='day')
    company_id = fields.Many2one("res.company", "Company", default=lambda self: self.env.company)

    @api.constrains('base_off', 'working_hours', 'check_out', 'quantity_period')
    def _check_working_hours(self):
        for rule in self:
            if (
                rule.base_off == 'quantity' 
                and not rule.working_hours_from_contract
                and not rule.working_hours
            ):
                raise ValidationError(self.env._("Rule '%(name)s' is based off quantity, but the usual amount of work hours is not specified"), name=rule.name)

            if rule.base_off == 'quantiy' and not rule.quantity_period:
                raise ValidationError(self.env._("Rule '%(name)s' is based off quantity, but the period is not specified"), name=rule.name)

    @api.constrains('base_off', 'working_hours', 'check_out')
    def _check_work_schedule(self):
        for rule in self:
            if (
                rule.base_off == 'timing' 
                and rule.timing_type == 'schedule'
                and not rule.resource_calendar_id
            ):
                raise ValidationError(self.env._("Rule %(name)s is based off timing, but the usual work times are not specified"))

    def _get_local_time_start(self, date, tz):
        self.ensure_one()
        ret = _midnight(date) + relativedelta(hours=self.timing_start)
        return _naive_utc(tz.localize(ret))

    def _get_local_time_stop(self, date, tz):
        self.ensure_one()
        if self.timing_stop == 24:
            ret = datetime.combine(date, datetime.max.time())
            return _naive_utc(tz.localize(ret))
        ret = _midnight(date) + relativedelta(hours=self.timing_stop)
        return _naive_utc(tz.localize(ret))

    def _get1_timing_overtime_intervals(self, attendances, version_map):
        self.ensure_one()
        attendances.employee_id.ensure_one()
        assert self.base_off == 'timing'

        employee = attendances.employee_id
        start_dt = min(attendances.mapped('check_in'))
        end_dt = max(attendances.mapped('check_out'))

        if self.timing_type in ['work_days', 'non_work_days']:
            assert self.timing_start and self.timing_stop

            unusual_days = self.company_id.resource_calendar_id._get_unusual_days(start_dt, end_dt)
            print(unusual_days)
            
            attendance_intervals = []
            for date, day_attendances in attendances.filtered(
                lambda att: unusual_days[att.date.strftime('%Y-%m-%d')] == (self.timing_type == 'non_work_days')
            ).grouped('date').items():
                tz = timezone(version_map[employee][date]._get_tz())
                time_start = self._get_local_time_start(date, tz)
                time_stop = self._get_local_time_stop(date, tz)

                attendance_intervals.extend([(
                        max(time_start, attendance.check_in),
                        min(time_stop, attendance.check_out),
                        attendance,
                    ) for attendance in day_attendances
                    if time_start <= attendance.check_out and attendance.check_in <= time_stop
                ])

            return Intervals(attendance_intervals, keep_distinct=True)

        attendance_intervals = [
            (att.check_in, att.check_out, att)
            for att in attendances
        ]

        resource = attendances.employee_id.resource_id
        # NOT really in spec actually but feels needed: TODO remove?
        # if self.timing_type == 'employee':
        #     work_intervals = Intervals()
        #     for version in set(version_map[employee]):
        #         tz = version._get_tz()
        #         version_start = tz.localize(_midnight(version.date_start))
        #         version_end = tz.localize(
        #              datetime.combine(version.date_end, datetime.max.time())
        #         )
        #         work_schedule = version.resource_calendar_id
        #              
        #         for lunch in [False, True]:
        #             work_intervals |= Intervals(
        #                 (_naive_utc(start), _naive_utc(end), records) 
        #                 for (start, end, records) 
        #                 in work_schedule._attendance_intervals_batch(
        #                     max(utc.localize(start_dt), version_start),
        #                     min(utc.localize(end_dt), version_end),
        #                     resource,
        #                     lunch=lunch,
        #                 )[resource.id]
        work_intervals = Intervals()
        if self.timing_type == 'schedule':
            work_schedule = self.resource_calendar_id
            for lunch in [False, True]:
                work_intervals |= Intervals(
                    (_naive_utc(start), _naive_utc(end), records) 
                    for (start, end, records) 
                    in work_schedule._attendance_intervals_batch(
                        utc.localize(start_dt),
                        utc.localize(end_dt),
                        resource,
                        lunch=lunch,
                    )[resource.id]
                )
        return Intervals(attendance_intervals, keep_distinct=True) - work_intervals

    def _get_overtime_intervals(self, attendances, version_map):
        """ return all overtime over the attendances (all of the SAME employee)
            as a list of `Intervals` sets with the rule as the recordset
            generated by `timing` rules in self
        """
        attendances.employee_id.ensure_one()
        employee = attendances.employee_id
        if not attendances:
            return [Intervals(keep_distinct=True)]

        # Timing based
        timing_intervals_list = []
        all_timing_overtime_intervals = Intervals(keep_distinct=True)
        for rule in self.filtered(lambda r: r.base_off == 'timing'):
            new_intervals = rule._get1_timing_overtime_intervals(attendances, version_map)
            all_timing_overtime_intervals |= new_intervals
            timing_intervals_list.append(
                _replace_interval_records(new_intervals, rule)
            )

        # Quantity Based
        periods = ['day', 'week']
        def get_period_keys(dt, tz):
            day = dt.astimezone(tz).date()
            return {
                'day': day,
                'week': day - relativedelta(days=day.weekday()),
            }

        work_hours_by = {period: defaultdict(lambda: 0) for period in periods}
        intervals_by = {period: defaultdict(list) for period in periods}
        overtime_hours_by = {period: defaultdict(lambda: 0) for period in periods}
        timing_overtimes_by = {period: defaultdict(list) for period in periods}
        for attendance in attendances:
            print(employee)
            tz = timezone(version_map[employee][attendance.date]._get_tz())
            for period, key in get_period_keys(attendance.check_in, tz).items():
                work_hours_by[period][key] += attendance.worked_hours
                intervals_by[period][key].append(
                    (attendance.check_in, attendance.check_out, set())
                )
        for start, end, attendance in all_timing_overtime_intervals:
            tz = timezone(version_map[employee][attendance.date]._get_tz())
            for period, key in get_period_keys(start, tz).items():
                overtime_hours_by[period][key] = (end - start).seconds / 3600
                timing_overtimes_by[period][key].append((start, end, set()))

        quantity_intervals_list = []
        for rule in self.filtered(lambda r: r.base_off == 'quantity'):
            period = rule.quantity_period
            for date in intervals_by[period]:
                # TODO extract in method _get_employee_expected_hours?
                if rule.working_hours_from_contract:
                    schedule = version_map[employee][date].resource_calendar_id
                    expected_hours = {
                        'day': schedule.hours_per_day,
                        'week': schedule.hours_per_week,
                    }[period]
                else:
                    expected_hours = rule.working_hours

                overtime_quantity = work_hours_by[period][date] - expected_hours
                if overtime_quantity <= 0:
                    continue  # TODO handle negative
                elif overtime_quantity < overtime_hours_by[period][date]:
                    quantity_intervals_list.append(_last_hours_as_intervals(
                        starting_intervals=timing_overtimes_by[period][date],
                        hours=overtime_quantity,
                        records=rule,
                    ))
                else:
                    quantity_intervals_list.append(_last_hours_as_intervals(
                        starting_intervals=intervals_by[period][date],
                        hours=overtime_quantity-overtime_hours_by[period][date],
                        records=rule,
                    ) | _replace_interval_records(timing_overtimes_by[period][date], rule))
        return _record_overlap_intervals([*timing_intervals_list, *quantity_intervals_list])

    def process_rules(self, attendances):
        date_start, date_end = attendances._get_week_date_range()
        # all attendances where overtimes are mutually affected by an attendance in `attendances`
        all_attendances = self.env['hr.attendance'].search([
            ('date', '>=', date_start),
            ('date', '<=', date_end),
            ('employee_id', 'in', attendances.employee_id.ids),
        ])
        version_map = all_attendances._get_versions_by_employee_and_date()

        vals_list = []
        for employee, attendances in all_attendances.grouped('employee_id').items():
            intervals = self._get_overtime_intervals(attendances, version_map)
            print(*intervals, sep='\n')
            vals_list.extend({
                'time_start': start,
                'time_stop': stop,
                'duration': (stop - start).seconds / 3600,
                'employee_id': employee.id,
                'date': start.astimezone(timezone(employee.tz)).date(),
                **rules._extra_overtime_vals(),  # pay_rate, give_as_time_off
                } for start, stop, rules in intervals
            )

        print(*vals_list, sep='\n')
        self.env['hr.attendance.overtime.line'].create(vals_list)

    def _extra_overtime_vals(self):
        return {}
