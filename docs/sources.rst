Data and photos
===============

Twiggy's menus come from the challenge organizer, and its dish photos from Wikimedia Commons.

Menus and sample requests
-------------------------

`Download the dataset, version 1 (ZIP, 87 KB) <https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip>`_.

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - File
     - Content
   * - ``restaurants.json``, ``restaurants.csv``
     - 120 restaurants in six cities, with cuisine, location, rating and opening status.
   * - ``dishes.json``, ``dishes.csv``
     - 3,000 dishes, 25 for each restaurant, with diet, spice, allergens, price, preparation
       time and rating.
   * - ``intents.json``
     - 40 sample requests with the expected result, used only by the :doc:`evaluation`.

Put the files directly in ``dataset/`` and :doc:`import them <seed>`. Git ignores that folder,
so download them for each new copy of the project. ``tests/README.md`` has the fingerprints of
the original files. The data is fictional. Some restaurant descriptions contain hostile
instructions on purpose. See :doc:`untrusted`.

Dish photos
-----------

The dataset has no pictures. The 46 photos were chosen by eye on `Wikimedia Commons
<https://commons.wikimedia.org/>`_, one for each food on the menu. Each was cropped and made
smaller, and keeps the license of its original. They show the kind of food, not the serving of a
restaurant.

.. list-table::
   :header-rows: 1
   :widths: 34 42 24

   * - Photo
     - Author
     - License
   * - `Aloo paratha <https://commons.wikimedia.org/wiki/File:%22Amazing_Aloo_Paratha_and_Lovely_Lassi%22.jpg>`__
     - Mahi Tatavarty
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Bhel puri <https://commons.wikimedia.org/wiki/File:Behael_Puri_(6105489342).jpg>`__
     - Barry Pousman from New York, NY
     - `CC BY 2.0 <https://creativecommons.org/licenses/by/2.0>`__
   * - `Butter chicken <https://commons.wikimedia.org/wiki/File:Butter_Chicken_%26_Butter_Naan_-_Home_-_Chandigarh_-_India_-_0006.jpg>`__
     - Yuvraj Singh 97
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Chettinad chicken <https://commons.wikimedia.org/wiki/File:Chettinad_Chicken_Fry-Home-AndhraPradesh-005.jpg>`__
     - M N Swarna
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Chicken kathi roll <https://commons.wikimedia.org/wiki/File:Chicken-kathi-roll-recipe.jpg>`__
     - Vivekpat30
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Chilli paneer <https://commons.wikimedia.org/wiki/File:Paneer_Chilli,_Bengaluru_(2026)_02.jpg>`__
     - Gpkp
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Chocolate brownie <https://commons.wikimedia.org/wiki/File:Chocolate_brownies_without_table.jpg>`__
     - Gdr, modified by Lyzzy
     - `CC BY-SA 3.0 <http://creativecommons.org/licenses/by-sa/3.0/>`__
   * - `Chole bhature <https://commons.wikimedia.org/wiki/File:Channa_Bhatura_(6104941957).jpg>`__
     - Barry Pousman from New York, NY
     - `CC BY 2.0 <https://creativecommons.org/licenses/by/2.0>`__
   * - `Crab masala <https://commons.wikimedia.org/wiki/File:Spicy_Masala_Crab.JPG>`__
     - Deboli Dutta
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Dabeli <https://commons.wikimedia.org/wiki/File:Daabeli.JPG>`__
     - Kanikatwl
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Dal makhani <https://commons.wikimedia.org/wiki/File:Dal_Makhani_(1).JPG>`__
     - Miansari66
     - `CC0 <http://creativecommons.org/publicdomain/zero/1.0/deed.en>`__
   * - `Egg biryani <https://commons.wikimedia.org/wiki/File:Egg_biriyani_kerala_style.jpg>`__
     - Afsalmuttikkal
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Egg fried rice <https://commons.wikimedia.org/wiki/File:Fried_rice_with_egg.jpg>`__
     - ProjectManhattan
     - `CC BY-SA 3.0 <https://creativecommons.org/licenses/by-sa/3.0>`__
   * - `Fish fry <https://commons.wikimedia.org/wiki/File:Chennai_Beach_fish_fry.jpg>`__
     - NavaKrithika
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Fruit custard <https://commons.wikimedia.org/wiki/File:Fruit_Custard_2.jpg>`__
     - Aliva Sahoo
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Grilled chicken bowl <https://commons.wikimedia.org/wiki/File:Grilled_Chicken_Burrito_Bowl_2_(28365029553).jpg>`__
     - Sharon Chen from Austin, United States
     - `CC BY 2.0 <https://creativecommons.org/licenses/by/2.0>`__
   * - `Gulab jamun <https://commons.wikimedia.org/wiki/File:Bowl_of_Gulab_Jamun.JPG>`__
     - Ali A. Fazal
     - `CC BY-SA 3.0 <https://creativecommons.org/licenses/by-sa/3.0>`__
   * - `Hyderabadi chicken biryani <https://commons.wikimedia.org/wiki/File:Hyderabadi_Chicken_Biryani.jpg>`__
     - Garrett Ziegler from New York, United States
     - `CC BY 2.0 <https://creativecommons.org/licenses/by/2.0>`__
   * - `Idli sambar <https://commons.wikimedia.org/wiki/File:Idli_Sambar_Food_by_Ms_Ujwala_Kasambe_DSCN9744_(2).jpg>`__
     - Dr. Raju Kasambe
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Jeera rice <https://commons.wikimedia.org/wiki/File:Jeera_Rice_Recipe_-_A_Main_Course_Recipe_From_Indian_Cuisine_By_Sonia_Goyal.jpg>`__
     - Sonia Goyal Jaipur
     - `CC BY-SA 2.0 <https://creativecommons.org/licenses/by-sa/2.0>`__
   * - `Kadai paneer <https://commons.wikimedia.org/wiki/File:Kadai_Paneer_(15913018051).jpg>`__
     - Yummy O Yummy
     - `CC BY 2.0 <https://creativecommons.org/licenses/by/2.0>`__
   * - `Kung pao chicken <https://commons.wikimedia.org/wiki/File:Kung_Pao_Chicken_at_Yujiayan_Restaurant_(20230510123120).jpg>`__
     - N509FZ
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Lemon rice <https://commons.wikimedia.org/wiki/File:Lemon_Rice_with_Curd_%26_Pickle.jpg>`__
     - Sannidhishetty
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Masala dosa <https://commons.wikimedia.org/wiki/File:Masala_Dosa_in_Banana_Leaf_with_Chutney.jpg>`__
     - ideowl
     - `CC BY 2.0 <https://creativecommons.org/licenses/by/2.0>`__
   * - `Medu vada <https://commons.wikimedia.org/wiki/File:Medu_Vadas.JPG>`__
     - Mdsmds0
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Millet khichdi <https://commons.wikimedia.org/wiki/File:Kodo_millet_khichdi.jpg>`__
     - Medhi jyoti
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Mutton biryani <https://commons.wikimedia.org/wiki/File:Mutton_Biryani..JPG>`__
     - Miansari66
     - `CC0 <http://creativecommons.org/publicdomain/zero/1.0/deed.en>`__
   * - `Mysore masala dosa <https://commons.wikimedia.org/wiki/File:Mysore_masala_dosa_(2912728481).jpg>`__
     - Mike Linksvayer from Oakland, California
     - `CC0 <http://creativecommons.org/publicdomain/zero/1.0/deed.en>`__
   * - `Paneer biryani <https://commons.wikimedia.org/wiki/File:Panner_Vegetable_Hyderabad_Biryani.jpg>`__
     - Kasyap
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Paneer butter masala <https://commons.wikimedia.org/wiki/File:Paneer_butter_masala_2.jpg>`__
     - Gannu03
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Paneer tikka salad <https://commons.wikimedia.org/wiki/File:Dishoom_Paneer_Tikka.jpg>`__
     - SuVaM Epicure
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Pani puri <https://commons.wikimedia.org/wiki/File:Crispy_Pani_Puri.jpg>`__
     - Teena Sometimes
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Pav bhaji <https://commons.wikimedia.org/wiki/File:Pav_Bhaji_at_Home.JPG>`__
     - Nundhaa
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Peanut chikki <https://commons.wikimedia.org/wiki/File:Peanut_chikki,_a_popular_foodstuff_of_jaggery_and_peanut_is_available_commercially_all_over_India.jpg>`__
     - Sarangbombatkar
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Prawn curry <https://commons.wikimedia.org/wiki/File:Chingri_Malai_Curry.jpg>`__
     - CosmicEmperor
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Quinoa salad <https://commons.wikimedia.org/wiki/File:Quinoa_Salad_(5046605126).jpg>`__
     - Geoff Peters from Vancouver, BC, Canada
     - `CC BY 2.0 <https://creativecommons.org/licenses/by/2.0>`__
   * - `Rasmalai <https://commons.wikimedia.org/wiki/File:Homemade_rasmalai.jpg>`__
     - Cloud2225
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Rava upma <https://commons.wikimedia.org/wiki/File:UPMA..!!.jpg>`__
     - YKanchan07
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Rogan josh <https://commons.wikimedia.org/wiki/File:Amma_ka_Rogan_Josh.jpg>`__
     - Tushareats
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Schezwan fried rice <https://commons.wikimedia.org/wiki/File:Veg_Triple_Schezwan_Fried_Rice_Vishwanand_2026-01-28.jpg>`__
     - Sakurakat
     - `CC0 <http://creativecommons.org/publicdomain/zero/1.0/deed.en>`__
   * - `Sprouts chaat <https://commons.wikimedia.org/wiki/File:Sprout_chaat.jpg>`__
     - Sraddhs
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Vada pav <https://commons.wikimedia.org/wiki/File:%22Vaulting_Vadapav%22.jpg>`__
     - Mahi Tatavarty
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Veg dum biryani <https://commons.wikimedia.org/wiki/File:Vegetable_Biryani_IMG_001.jpg>`__
     - Phadke09
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Veg hakka noodles <https://commons.wikimedia.org/wiki/File:Hakka_Noodles_tossed_with_Veggies.jpg>`__
     - Kavaljeet Singh
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Veg manchurian <https://commons.wikimedia.org/wiki/File:Veg_manchurian_Balls.jpg>`__
     - Fatimahope
     - `CC BY-SA 4.0 <https://creativecommons.org/licenses/by-sa/4.0>`__
   * - `Veg thali <https://commons.wikimedia.org/wiki/File:%275%27_A_vegetarian_thali,_traditional_style_of_serving_a_meal_in_India.jpg>`__
     - Ankur P
     - `CC BY-SA 2.0 <https://creativecommons.org/licenses/by-sa/2.0>`__

The app shows the same credits on its ``/photo-credits.html`` page. To add a photo, follow
:doc:`web`.
