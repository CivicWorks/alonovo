import type { Company, ValueDef, ValueSnapshot, ValueGroup } from './types';

export function formatMoney(amount: number): string {
    if (amount >= 1000000) return `$${(amount / 1000000).toFixed(1)}M`;
    return `$${(amount / 1000).toFixed(0)}K`;
}

export function getGradeClass(grade: string): string {
    return `grade-${grade.charAt(0)}`;
}

export function scoreToGrade(score: number): string {
    // Cutoffs sit at exact thirds of each band (0.8 + 2/30 = 0.8667, ...). They used to be
    // written rounded to 3 decimals, so a score of exactly 0.8667 fell short of the 0.867 A cutoff.
    // EPS keeps floating-point averages like 0.86666... on the right side of a cutoff.
    const s = score + 1e-9;
    if (s >= 0.8) {
        if (s >= 0.8 + 4 / 30) return 'A+';
        if (s >= 0.8 + 2 / 30) return 'A';
        return 'A-';
    }
    if (s >= 0.3) {
        if (s >= 0.3 + 1 / 3) return 'B+';
        if (s >= 0.3 + 1 / 6) return 'B';
        return 'B-';
    }
    if (s >= -0.1) {
        if (s >= -0.1 + 4 / 15) return 'C+';
        if (s >= -0.1 + 2 / 15) return 'C';
        return 'C-';
    }
    if (s >= -0.5) {
        if (s >= -0.5 + 4 / 15) return 'D+';
        if (s >= -0.5 + 2 / 15) return 'D';
        return 'D-';
    }
    return 'F';
}

/**
 * Group value snapshots by display_group.
 * Values with the same display_group collapse into one group.
 * Values with empty display_group become their own single-value group.
 */
export function groupValues(values: ValueDef[], snapshots: ValueSnapshot[], weights?: Record<string, number>): ValueGroup[] {
    if (!snapshots || snapshots.length === 0) return [];

    const valMap = new Map(values.map(v => [v.slug, v]));
    const groupMap = new Map<string, { snapshots: ValueSnapshot[]; values: ValueDef[] }>();

    for (const snap of snapshots) {
        const valDef = valMap.get(snap.value_slug);
        if (!valDef) continue;

        // Weight 0 excludes non-fixed values entirely
        if (weights && !valDef.is_fixed) {
            const w = weights[snap.value_slug];
            if (w !== undefined && w === 0) continue;
        }

        // Key: display_group if set, otherwise the slug itself (ungrouped)
        const key = valDef.display_group || snap.value_slug;

        if (!groupMap.has(key)) {
            groupMap.set(key, { snapshots: [], values: [] });
        }
        const entry = groupMap.get(key)!;
        entry.snapshots.push(snap);
        if (!entry.values.some(v => v.slug === valDef.slug)) {
            entry.values.push(valDef);
        }
    }

    const groups: ValueGroup[] = [];

    for (const [key, entry] of groupMap) {
        const isGrouped = entry.values.length > 0 && entry.values[0].display_group !== '';
        const groupName = isGrouped ? key : entry.values[0]?.name || key;
        const order = entry.values[0]?.display_group_order || 0;
        const isDisqualifying = entry.values.some(v => v.is_disqualifying);

        // Group grade: if any disqualifying sub-value is F, group is F
        // Otherwise (weighted) average the sub-value scores
        let grade: string;
        let score: number;

        const hasDisqualifyingF = entry.snapshots.some(s => {
            const v = valMap.get(s.value_slug);
            return v?.is_disqualifying && s.grade.startsWith('F');
        });

        if (hasDisqualifyingF) {
            grade = 'F';
            score = -1;
        } else if (weights) {
            let weightedSum = 0;
            let totalWeight = 0;
            for (const s of entry.snapshots) {
                const v = valMap.get(s.value_slug);
                const w = v?.is_fixed ? 5 : (weights[s.value_slug] ?? 5);
                weightedSum += s.score * w;
                totalWeight += w;
            }
            score = totalWeight > 0 ? weightedSum / totalWeight : 0;
            grade = scoreToGrade(score);
        } else {
            score = entry.snapshots.reduce((sum, s) => sum + s.score, 0) / entry.snapshots.length;
            grade = scoreToGrade(score);
        }

        groups.push({ groupName, grade, score, isDisqualifying, order, snapshots: entry.snapshots, values: entry.values });
    }

    groups.sort((a, b) => a.order - b.order);
    return groups;
}

/**
 * Fewest issue groups a company needs before it gets an overall grade. With fewer, one issue
 * (often animal welfare alone) would decide a company's overall grade and put it at the top of
 * "best first" lists, so those companies show their per-issue grades instead.
 */
export const MIN_ISSUES_FOR_OVERALL = 2;   // same as the backend (core/grading.py ISSUES)

/**
 * Overall grades are on a curve (Alice Tepper Marlin, Dec 5: "If really graded on a curve would show As").
 * A company's overall score (the average of its issue scores) is ranked against every company that has
 * an overall score, and its percentile picks the letter. Each band is split into thirds for +, plain, -.
 * Bands, best first, as shares of graded companies: */
export const GRADE_CURVE: { letter: string; share: number }[] = [
    { letter: 'A', share: 0.10 },
    { letter: 'B', share: 0.25 },
    { letter: 'C', share: 0.35 },
    { letter: 'D', share: 0.20 },
    { letter: 'F', share: 0.10 },
];

// Companies the curve ranks against; set whenever the full company list is loaded (api.fetchCompanies).
let curveCompanies: Company[] = [];
const curveCache = new Map<string, number[]>();

export function setCurveCompanies(companies: Company[]) {
    curveCompanies = companies;
    curveCache.clear();
}

/** Score that decides the overall grade: 'F' for a disqualifying F, null when too few issues, else the average */
function overallScore(company: Company, values: ValueDef[], weights?: Record<string, number>): number | 'F' | null {
    const snaps = company.value_snapshots;
    if (!snaps || snaps.length === 0) return null;

    const groups = groupValues(values, snaps, weights);
    if (groups.length === 0) return null;

    // If any group with disqualifying values is F, overall is F
    for (const g of groups) {
        if (g.isDisqualifying && g.grade === 'F') return 'F';
    }

    // A disqualifying F stands on its own; any other overall grade needs enough issues
    // Issues checked = findings, not groups: groups only decide how findings are averaged (same as core/grading.py)
    if (groups.reduce((n, g) => n + g.snapshots.length, 0) < MIN_ISSUES_FOR_OVERALL) return null;

    if (weights) {
        // Weighted average across groups; group weight = max weight of its values
        let weightedSum = 0;
        let totalWeight = 0;
        for (const g of groups) {
            let groupWeight = 0;
            for (const v of g.values) {
                const w = v.is_fixed ? 5 : (weights[v.slug] ?? 5);
                groupWeight = Math.max(groupWeight, w);
            }
            weightedSum += g.score * groupWeight;
            totalWeight += groupWeight;
        }
        return totalWeight > 0 ? weightedSum / totalWeight : 0;
    }

    // Flat average across group scores
    return groups.reduce((sum, g) => sum + g.score, 0) / groups.length;
}

/** Sorted overall scores of all curve companies, for these values and weights */
function curveScores(values: ValueDef[], weights?: Record<string, number>): number[] {
    const key = values.length + '|' + (weights ? JSON.stringify(weights) : '');
    let scores = curveCache.get(key);
    if (!scores) {
        scores = [];
        for (const c of curveCompanies) {
            const s = overallScore(c, values, weights);
            if (typeof s === 'number') scores.push(s);
        }
        scores.sort((a, b) => a - b);
        curveCache.set(key, scores);
    }
    return scores;
}

/** Letter for a score's place on the curve. Ties share a place (midpoint rank). */
function curveGrade(score: number, scores: number[]): string {
    const n = scores.length;
    let below = 0, equal = 0;
    for (const s of scores) {
        if (s < score - 1e-9) below++;
        else if (Math.abs(s - score) <= 1e-9) equal++;
    }
    // Share of companies ranked above this one (0 = best)
    const fromTop = 1 - (below + equal / 2) / n;
    let start = 0;
    for (const band of GRADE_CURVE) {
        const end = start + band.share;
        if (fromTop < end || band === GRADE_CURVE[GRADE_CURVE.length - 1]) {
            if (band.letter === 'F') return 'F';
            const third = (fromTop - start) / band.share;
            return band.letter + (third < 1 / 3 ? '+' : third < 2 / 3 ? '' : '-');
        }
        start = end;
    }
    return 'F';
}

// The curve needs enough companies to rank against; with fewer, fixed cutoffs are used
const MIN_COMPANIES_FOR_CURVE = 20;

/**
 * Overall grade: average across groups (not individual values), graded on the curve.
 * Each group counts once regardless of how many sub-values it has.
 * If any disqualifying value has F, overall is F.
 */
export function computeOverallGrade(company: Company, values: ValueDef[], weights?: Record<string, number>): string | null {
    // Without personal weights the grade is the backend's (core/grading.py): the same on this site,
    // shoppingforabetter.world and the scanner, curved inside the company's own category
    if (!weights && company.overall_grade !== undefined) return company.overall_grade;
    const score = overallScore(company, values, weights);
    if (score === null || score === 'F') return score;
    const scores = curveScores(values, weights);
    if (scores.length < MIN_COMPANIES_FOR_CURVE) return scoreToGrade(score);
    return curveGrade(score, scores);
}


/** URL slug for a display group or value name, e.g. "Worker Rights" -> "worker-rights" */
export function groupSlug(name: string): string {
    return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');
}

export interface FilterOption {
    key: string;        // display_group name or value slug (what the filter matches on)
    label: string;
    order: number;
    slug: string;       // URL slug for /values/<slug>
    children: { key: string; label: string; slug: string }[];  // sub-values of a group
}

/** Build filter options from value definitions: one entry per display_group (with its sub-values) or per ungrouped value */
export function buildFilterOptions(values: ValueDef[]): FilterOption[] {
    const map = new Map<string, FilterOption>();
    for (const v of values) {
        const key = v.display_group || v.slug;
        if (!map.has(key)) {
            map.set(key, {
                key,
                label: v.display_group || v.name,
                order: v.display_group_order,
                slug: groupSlug(v.display_group || v.slug),
                children: [],
            });
        }
        if (v.display_group) {
            map.get(key)!.children.push({ key: v.slug, label: v.name, slug: v.slug });
        }
    }
    return [...map.values()].sort((a, b) => a.order - b.order || a.label.localeCompare(b.label));
}
