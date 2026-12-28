import moment from 'moment-timezone';
import {IEventItem, IPlanningItem} from 'superdesk-planning/client/interfaces';
import {eventUtils, timeUtils} from 'superdesk-planning/client/utils';

const ALL_DAY_DUE_HOUR = 20;
const NO_END_TIME_DUE_OFFSET_HOURS = 2;

/**
 * All-day Events, and TBC Events without an end time, store their end day as a UTC date.
 * Set the due time on that day in the Event's timezone.
 */
const getDateOnlyDueDate = (eventItem: IEventItem): moment.Moment => {
    const day = moment.utc(eventItem.dates.end ?? eventItem.dates.start).format('YYYY-MM-DD');
    const dueDate = `${day}T${ALL_DAY_DUE_HOUR}:00:00`;

    return eventItem.dates.tz ? moment.tz(dueDate, eventItem.dates.tz) : moment(dueDate);
};

export const getEventDateContext = (eventItem?: IEventItem, planningItem?: IPlanningItem) => {
    const tz = eventItem?.dates?.tz;
    const fallback = moment(planningItem?.planning_date);

    const toEventTz = (value?: moment.MomentInput) => {
        if (value == null) {
            return fallback.clone();
        }

        return tz ? timeUtils.getDateInRemoteTimeZone(value as moment.Moment, tz) : moment(value);
    };

    const start = toEventTz(eventItem?.dates?.start);
    const end = toEventTz(eventItem?.dates?.end);

    const isAllDay =
        !!eventItem?.dates?.all_day ||
        (!!eventItem?.dates?.start &&
            !!eventItem?.dates?.end &&
            eventUtils.isEventAllDay({
                ...eventItem,
                dates: {...eventItem.dates, start, end},
            }));

    return {start, end, isAllDay};
};

export const getCoverageDueDate = (
    item: IPlanningItem | IEventItem,
    relatedEvent?: IEventItem,
): moment.Moment | null => {
    const planningItem = item.type === 'event' ? undefined : item;
    const eventItem = relatedEvent ?? (item.type === 'event' ? item : undefined);
    const {start, end, isAllDay} = getEventDateContext(eventItem, planningItem);
    let coverageTime: moment.Moment | null = null;

    if (
        eventItem?.dates?.start != null &&
        eventItem.dates.no_end_time === true &&
        eventItem.dates.all_day !== true &&
        !eventItem._time_to_be_confirmed
    ) {
        // the end has no time, so use the start, even if that moves the due date into the next day
        coverageTime = start.clone().add(NO_END_TIME_DUE_OFFSET_HOURS, 'hours');
    } else if (
        (eventItem?.dates?.all_day === true || eventItem?.dates?.no_end_time === true) &&
        (eventItem.dates.end ?? eventItem.dates.start) != null
    ) {
        coverageTime = getDateOnlyDueDate(eventItem);
    } else if (eventItem && isAllDay) {
        coverageTime = end.clone();
        coverageTime.set('hour', ALL_DAY_DUE_HOUR);
        coverageTime.set('minute', 0);
        coverageTime.set('second', 0);
    } else if (eventItem && eventItem._time_to_be_confirmed) {
        coverageTime = end.clone();
        coverageTime.set('hour', ALL_DAY_DUE_HOUR);
        coverageTime.set('minute', 0);
        coverageTime.set('second', 0);
    } else if (eventItem) {
        coverageTime = end.clone();
        coverageTime.add(1, 'hour');
        if (!coverageTime.isSame(end, 'day')) {
            // make sure we're not going into the next day
            coverageTime = end.clone();
        }
    } else if (planningItem) {
        coverageTime = moment(planningItem.planning_date);
    }

    return coverageTime;
};
