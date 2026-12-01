// Product catalogue: 60 products, deterministic, interleaved across 5 categories.
(function () {
  var CATEGORIES = ['Jackets', 'Shoes', 'Bags', 'Accessories', 'Trousers'];
  var NAMES = {
    Jackets: ['Trail Jacket', 'Rain Shell', 'Storm Parka', 'Windbreaker Lite', 'Fleece Zip', 'Down Vest',
      'Softshell Pro', 'Harbour Coat', 'Denim Jacket', 'Bomber Classic', 'Quilted Liner', 'Summit Anorak'],
    Shoes: ['Trail Runner', 'City Sneaker', 'Leather Boot', 'Hiking Boot', 'Canvas Slip-on', 'Rain Boot',
      'Winter Boot', 'Court Sneaker', 'Suede Loafer', 'Sport Sandal', 'Ankle Boot', 'Racer Sneaker'],
    Bags: ['Alpine Backpack', 'Canvas Tote', 'Messenger Bag', 'Duffel 40L', 'Day Pack', 'Laptop Sleeve',
      'Hip Pouch', 'Roll-top Pack', 'Weekender', 'Gym Sack', 'Camera Bag', 'Shopper Basket'],
    Accessories: ['Wool Beanie', 'Merino Socks', 'Leather Belt', 'Silk Scarf', 'Sun Cap', 'Rain Hat',
      'Touch Gloves', 'Sport Watch', 'Slim Wallet', 'Retro Sunglasses', 'Neck Gaiter', 'Key Strap'],
    Trousers: ['Cargo Pants', 'Slim Chinos', 'Trail Shorts', 'Fleece Joggers', 'Rain Pants', 'Straight Denim',
      'Linen Trousers', 'Hiking Pants', 'Cord Pants', 'Thermal Leggings', 'Ski Pants', 'Travel Pants']
  };
  var SIZES = {
    Jackets: ['S', 'M', 'L', 'XL'], Trousers: ['S', 'M', 'L', 'XL'],
    Shoes: ['40', '41', '42', '43', '44', '45'], Bags: ['One size'], Accessories: ['One size']
  };
  var PALETTE = ['Black', 'Navy', 'Green', 'Red', 'Grey'];
  var PRODUCTS = [];
  for (var i = 0; i < 60; i++) {
    var cat = CATEGORIES[i % 5];
    var colours = [];
    for (var k = 0; k < 4; k++) colours.push(PALETTE[(i + k) % 5]);
    PRODUCTS.push({
      id: i + 1,
      name: NAMES[cat][Math.floor(i / 5)],
      category: cat,
      price: Math.round(((15 + (i * 29) % 85) + i / 100) * 100) / 100,
      sizes: SIZES[cat],
      colours: colours,
      description: 'A dependable ' + NAMES[cat][Math.floor(i / 5)].toLowerCase() + ' for everyday use.'
    });
  }
  window.KIOSK_CATEGORIES = CATEGORIES;
  window.KIOSK_PRODUCTS = PRODUCTS;
})();
