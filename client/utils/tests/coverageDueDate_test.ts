import moment from 'moment-timezone';
import {IEventItem, IPlanningItem} from 'superdesk-planning/client/interfaces';
import {getEventDateContext, getCoverageDueDate} from '../coverageDueDate';

jest.mock('superdesk-planning/client/utils', () => ({
    eventUtils: {
        isEventAllDay: (item: IEventItem): boolean => {
            if (item.dates?.all_day === true) {
                return true;
            }

            const start = moment(item.dates?.start);
            const end = moment(item.dates?.end);

            return start.isSame(end, 'day') &&
                start.isSame(start.clone().startOf('day'), 'minute') &&
                end.isSame(end.clone().endOf('day'), 'minute');
        },
    },
    timeUtils: {
        getDateInRemoteTimeZone: (date: moment.MomentInput, tz: string) =>
            moment.tz(date, tz),
        localTimeZone: () => 'UTC',
    },
}));

interface TimezoneCase {
    name: string;
    tz: string;
}

const timezones: TimezoneCase[] = [
    {name: 'Toronto', tz: 'America/Toronto'},
    {name: 'Prague', tz: 'Europe/Prague'},
    {name: 'Tokyo', tz: 'Asia/Tokyo'},
];

// Helper to create UTC timestamps that map to specific local times
const utc = (localTime: string, tz: string) =>
    moment.tz(localTime, tz).utc().format();

describe('coverageDueDate', () => {
    describe.each([
        {name: 'single-day', start: '2026-07-01T14:00:00', endDay: '2026-07-01', due: '2026-07-01T16:00:00'},
        {name: 'multi-day', start: '2026-07-01T14:00:00', endDay: '2026-07-03', due: '2026-07-01T16:00:00'},
        {name: 'late starting', start: '2026-07-01T23:00:00', endDay: '2026-07-01', due: '2026-07-02T01:00:00'},
    ])('$name events without an end time', ({start, endDay, due}) => {
        it.each(timezones)('sets the due date to start + 2 hours in $name timezone', ({tz}) => {
            const event = {
                type: 'event',
                dates: {
                    start: utc(start, tz),
                    end: `${endDay}T00:00:00+0000`,
                    tz,
                    all_day: false,
                    no_end_time: true,
                },
            } as IEventItem;
            const planning = {type: 'planning', planning_date: utc(start, tz)} as unknown as IPlanningItem;
            const expected = moment.tz(due, tz).format();

            expect(getCoverageDueDate(event)?.format()).toBe(expected);
            expect(getCoverageDueDate(event, event)?.format()).toBe(expected);
            expect(getCoverageDueDate(planning, event)?.format()).toBe(expected);
        });
    });

    it('uses local time for an event without an end time and without a timezone', () => {
        const event = {
            type: 'event',
            dates: {
                start: moment('2026-07-01T14:00:00').toISOString(),
                end: '2026-07-01T00:00:00+0000',
                all_day: false,
                no_end_time: true,
            },
        } as unknown as IEventItem;

        expect(getCoverageDueDate(event)?.format()).toBe(moment('2026-07-01T16:00:00').format());
    });

    it.each(timezones)('uses the start of ingested events, which end at 23:59 without an end time, in $name timezone', ({tz}) => {
        const event = {
            type: 'event',
            dates: {
                start: utc('2026-07-01T00:00:00', tz),
                end: utc('2026-07-01T23:59:59', tz),
                tz,
                all_day: false,
                no_end_time: true,
            },
        } as unknown as IEventItem;

        expect(getCoverageDueDate(event)?.format()).toBe(moment.tz('2026-07-01T02:00:00', tz).format());
    });

    it.each([
        {name: 'all-day', flags: {all_day: true}, item: {}},
        {name: 'TBC', flags: {}, item: {_time_to_be_confirmed: true}},
    ])('keeps 20:00 on the final day for $name events flagged as having no end time', ({flags, item}) => {
        const tz = 'America/Toronto';
        const event = {
            type: 'event',
            dates: {
                start: '2026-07-01T00:00:00+0000',
                end: '2026-07-03T00:00:00+0000',
                tz,
                no_end_time: true,
                ...flags,
            },
            ...item,
        } as IEventItem;

        expect(getCoverageDueDate(event)?.format()).toBe(moment.tz('2026-07-03T20:00:00', tz).format());
    });

    it.each(timezones)('uses the parent event for timed coverage due dates in $name timezone', ({tz}) => {
        const event = {
            type: 'event',
            dates: {
                start: utc('2026-07-01T14:00:00', tz),
                end: utc('2026-07-01T18:00:00', tz),
                tz,
            },
        } as IEventItem;
        const expected = moment.tz('2026-07-01T19:00:00', tz).format();

        expect(getCoverageDueDate(event)?.format()).toBe(expected);
        expect(getCoverageDueDate(event, event)?.format()).toBe(expected);
    });

    it.each([
        {end: '2026-07-01T18:00:00', due: '2026-07-01T19:00:00'},
        {end: '2026-07-01T23:30:00', due: '2026-07-01T23:30:00'},
    ])('uses local time for a direct event without a timezone ending at $end', ({end, due}) => {
        const event = {
            type: 'event',
            dates: {
                start: moment('2026-07-01T14:00:00').toISOString(),
                end: moment(end).toISOString(),
            },
        } as IEventItem;
        const context = getEventDateContext(event);

        expect(context.start.format()).toBe(moment('2026-07-01T14:00:00').format());
        expect(context.end.format()).toBe(moment(end).format());
        expect(getCoverageDueDate(event)?.format()).toBe(moment(due).format());
    });

    it.each(timezones)('uses the parent event for all-day coverage due dates in $name timezone', ({tz}) => {
        const event = {
            type: 'event',
            dates: {
                start: '2026-07-01T00:00:00+0000',
                end: '2026-07-03T00:00:00+0000',
                tz,
                all_day: true,
            },
        } as IEventItem;
        const expected = moment.tz('2026-07-03T20:00:00', tz).format();

        expect(getCoverageDueDate(event)?.format()).toBe(expected);
        expect(getCoverageDueDate(event, event)?.format()).toBe(expected);
    });

    it.each(timezones)('uses the parent event for TBC coverage due dates in $name timezone', ({tz}) => {
        const event = {
            type: 'event',
            dates: {
                start: utc('2026-07-01T10:00:00', tz),
                end: utc('2026-07-01T18:00:00', tz),
                tz,
            },
            _time_to_be_confirmed: true,
        } as IEventItem;
        const expected = moment.tz('2026-07-01T20:00:00', tz).format();

        expect(getCoverageDueDate(event)?.format()).toBe(expected);
        expect(getCoverageDueDate(event, event)?.format()).toBe(expected);
    });

    it.each(timezones)('sets all-day event to 20:00 on the event day in $name timezone', ({tz}) => {
        // All-day Events are stored as UTC midnight of their day
        const event: any = {
            dates: {
                start: '2026-07-01T00:00:00+0000',
                end: '2026-07-01T00:00:00+0000',
                tz,
                all_day: true,
            },
        };
        const planning: any = {planning_date: '2026-07-01T00:00:00+0000'};

        const result = getCoverageDueDate(planning, event);

        expect(result?.format()).toBe(moment.tz('2026-07-01T20:00:00', tz).format());
    });

    it.each(timezones)('sets multi-day all-day event to 20:00 on the last day in $name timezone', ({tz}) => {
        const event: any = {
            dates: {
                start: '2026-07-01T00:00:00+0000',
                end: '2026-07-03T00:00:00+0000',
                tz,
                all_day: true,
            },
        };
        const planning: any = {planning_date: '2026-07-01T00:00:00+0000'};

        const result = getCoverageDueDate(planning, event);

        expect(result?.format()).toBe(moment.tz('2026-07-03T20:00:00', tz).format());
    });

    it.each(timezones)('sets TBC event to 20:00 on the event day in $name timezone', ({tz}) => {
        const event: any = {
            dates: {
                start: utc('2026-07-01T10:00:00', tz),
                end: utc('2026-07-01T18:00:00', tz),
                tz,
            },
            _time_to_be_confirmed: true,
        };
        const planning: any = {planning_date: utc('2026-07-01T00:00:00', tz)};

        const result = getCoverageDueDate(planning, event);

        expect(result?.format()).toBe(moment.tz('2026-07-01T20:00:00', tz).format());
    });

    it.each(timezones)('infers all-day dates in $name timezone without an all_day flag', ({tz}) => {
        const event = {
            dates: {
                start: utc('2026-07-01T00:00:00', tz),
                end: utc('2026-07-01T23:59:00', tz),
                tz,
            },
        } as IEventItem;
        const planning = {planning_date: utc('2026-07-01T00:00:00', tz)} as IPlanningItem;

        expect(getEventDateContext(event).isAllDay).toBe(true);
        expect(getCoverageDueDate(planning, event)?.format())
            .toBe(moment.tz('2026-07-01T20:00:00', tz).format());
    });

    it.each(timezones)('does not infer a multi-day event as all-day in $name timezone', ({tz}) => {
        const event = {
            dates: {
                start: utc('2026-07-01T00:00:00', tz),
                end: utc('2026-07-02T23:59:00', tz),
                tz,
            },
        } as IEventItem;
        const planning = {planning_date: utc('2026-07-01T00:00:00', tz)} as IPlanningItem;

        expect(getEventDateContext(event).isAllDay).toBe(false);
        expect(getCoverageDueDate(planning, event)?.format())
            .toBe(moment.tz('2026-07-02T23:59:00', tz).format());
    });

    it.each(timezones)('sets timed event to end + 1 hour on the same day in $name timezone', ({tz}) => {
        const event: any = {
            dates: {
                start: utc('2026-07-01T14:00:00', tz),
                end: utc('2026-07-01T18:00:00', tz),
                tz,
            },
        };
        const planning: any = {planning_date: utc('2026-07-01T00:00:00', tz)};

        const result = getCoverageDueDate(planning, event);

        expect(result?.format()).toBe(moment.tz('2026-07-01T19:00:00', tz).format());
    });

    it.each(timezones)('falls back to planning_date when event dates are missing in $name timezone', ({tz}) => {
        const event: any = {dates: {tz}};
        const planning: any = {planning_date: moment.tz('2026-07-01T12:00:00Z', 'UTC')};

        const {start, end} = getEventDateContext(event, planning);

        expect(start.format()).toBe(moment.tz('2026-07-01T12:00:00Z', 'UTC').format());
        expect(end.format()).toBe(moment.tz('2026-07-01T12:00:00Z', 'UTC').format());
    });
});
