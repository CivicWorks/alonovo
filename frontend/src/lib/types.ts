export interface CompanyScore {
    id: number;
    score: number;
    grade: string;
    raw_value: number;
    reason: string;
    computed_at: string;
    source_claim_uris: string[];
    company: number;
}

export interface ValueSnapshot {
    value_slug: string;
    value_name: string;
    score: number;
    grade: string;
    highlight_on_card: boolean;
    highlight_priority: number;
    display_text: string;
    display_icon: string;
    claim_uris: string[];
    computed_at: string;
}

export interface Badge {
    label: string;
    type: 'positive' | 'negative' | 'neutral';
    priority: number;
}

export interface Company {
    id: number;
    uri: string;
    ticker: string;
    name: string;
    sector: string;
    website?: string;
    scores: CompanyScore[];
    badges?: Badge[];
    value_snapshots?: ValueSnapshot[];
    category?: string | null;
    overall_grade?: string | null;        // on the curve in its category, from the backend
    overall_grade_plain?: string | null;  // curve off
    category_peers?: number | null;
}

export interface ClaimData {
    uri: string;
    subject: string;
    claim_type: string;
    amt: string | null;
    unit: string;
    label: string;
    effective_date: string | null;
    source_uri: string;
    how_known: string;
    statement: string;
    created_at: string;
}

export interface ValueDef {
    slug: string;
    name: string;
    description: string;
    value_type: string;
    is_fixed: boolean;
    is_disqualifying: boolean;
    min_weight: number;
    display_group: string;
    display_group_order: number;
    card_display_template: string;
    card_icon: string;
}

export interface ValueGroup {
    groupName: string;
    grade: string;
    score: number;
    isDisqualifying: boolean;
    order: number;
    snapshots: ValueSnapshot[];
    values: ValueDef[];
}

export interface User {
    id: number;
    email: string;
    username: string;
    is_staff: boolean;
    is_superuser: boolean;
}

export interface Product {
    id: number;
    name: string;
    brand_name: string;
    category: string;
    typical_price: string | null;
    barcode: string;
    product_type: string | null;
    image_url: string | null;
    image_credit?: { author: string; license: string; license_url: string; page: string } | null;
    company_name: string;
    company_ticker: string;
    company_id?: number;
}

export interface BrandMapping {
    brand_name: string;
    company_name: string;
    company_ticker: string;
    source: string;
    confidence: number;
    role?: string | null;
}
