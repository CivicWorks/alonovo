// Black Friday page: bigger purchases and where people buy them. Hand-picked from the companies
// Alonovo grades (by ticker); edit this list to change the page.
export const BLACK_FRIDAY_SECTIONS = [
    { title: 'Phones, laptops and TVs', tickers: ['AAPL', '005930.KS', 'GOOGL', 'MSFT', 'DELL', 'HPQ', 'GRMN'] },
    { title: 'Clothes, shoes and fashion', tickers: ['NKE', 'ADS.DE', 'LULU', 'UAA', 'LEVI', 'GPS', 'RL', 'PVH', 'TPR', 'VFC'] },
    { title: 'Home and appliances', tickers: ['WHR', 'HD', 'LOW'] },
    { title: 'Beauty', tickers: ['EL', 'ULTA'] },
    { title: 'Toys and entertainment', tickers: ['HAS', 'DIS'] },
    { title: 'Cars', tickers: ['TSLA', 'F', 'GM'] },
    { title: 'Where to buy', tickers: ['AMZN', 'WMT', 'TGT', 'COST', 'BBY', 'TJX', 'ROST', 'DKS', 'ASO'] },
];

// Database products shown on the Black Friday page (load_products_blackfriday)
export const BLACK_FRIDAY_PRODUCT_SOURCE = 'blackfriday_2026';

// Shopper-facing categories on the Black Friday page. `deals` are deal categories as the store
// lists them (Cause-Cart today); `products` are Product.category values from BLACK_FRIDAY_PRODUCT_SOURCE;
// `sections` are titles from BLACK_FRIDAY_SECTIONS above.
export const BLACK_FRIDAY_CATEGORIES = [
    { name: 'Electronics', deals: [], sections: ['Phones, laptops and TVs'],
      products: ['headphones', 'wearables', 'streaming', 'tvs', 'gaming', 'laptops', 'phones', 'speakers',
                 'computer_accessories', 'tablets', 'cameras', 'computers', 'smart_home'] },
    { name: 'Fashion', deals: ['Apparel', 'Jewelry', 'Accessories'], sections: ['Clothes, shoes and fashion'],
      products: ['apparel', 'footwear', 'outdoor'] },
    { name: 'Home', deals: ['Home Décor', 'Pet Supplies'], sections: ['Home and appliances'],
      products: ['kitchen', 'drinkware', 'home_appliances'] },
    { name: 'Toys', deals: [], sections: ['Toys and entertainment'],
      products: ['toys'] },
    { name: 'Beauty', deals: ['Beauty'], sections: ['Beauty'], products: ['personal_care'] },
    { name: 'Food', deals: ['Grocery & Gourmet Food', 'Beverages'], sections: [], products: [] },
];
