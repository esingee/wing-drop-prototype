import { expect, test } from '@playwright/test'

const shot = (name: string) => ({ path: `test-results/shots/${name}.png`, fullPage: true })

test('the demo script, start to finish, on fixtures', async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 420, height: 900 } })
  const student = await context.newPage()
  // Hosted: a visitor's phone view and demo panel are tabs of one browser, so they share a room.
  const desk = process.env.E2E_HOSTED === '1' ? await context.newPage() : await browser.newPage({ viewport: { width: 1280, height: 900 } })
  if (process.env.E2E_HOSTED === '1') await desk.setViewportSize({ width: 1280, height: 900 })
  const errors: string[] = []
  for (const page of [student, desk]) page.on('pageerror', (e) => errors.push(e.message))

  await desk.goto('/demo')
  await desk.getByRole('button', { name: 'Reset demo' }).click()
  await student.goto('/app')
  await expect(student.getByText('No drop right now')).toBeVisible()

  // Drop opens
  await desk.getByRole('button', { name: 'Jump to 10:28 pm Thu' }).click()
  await expect(student.getByTestId('drop-banner')).toContainText('H12 drop open')
  await student.screenshot(shot('01-home'))

  // Solo order with one cheap item
  await student.getByTestId('drop-banner').click()
  await student.screenshot(shot('02-drop'))
  await student.getByRole('link', { name: /Midnight Rolls/ }).click()
  await student.getByRole('button', { name: 'Add Paneer Kathi Roll' }).click()
  await student.screenshot(shot('03-menu'))
  await student.getByRole('link', { name: /View cart/ }).click()
  await expect(student.getByText('₹0 (was ₹25)')).toBeVisible()
  await expect(student.getByText(/^waived/)).toBeVisible()
  await expect(student.getByText('You save ₹25 with this drop')).toBeVisible()
  await student.reload()
  await expect(student.getByText('Paneer Kathi Roll', { exact: true })).toBeVisible()
  await student.screenshot(shot('04-cart'))
  await student.getByRole('link', { name: /Proceed to pay/ }).click()
  await student.getByRole('button', { name: /^Pay ₹/ }).click()
  await expect(student.getByText('Payment successful (simulated, no money moved)')).toBeVisible()
  await student.getByRole('link', { name: 'Track order' }).click()
  await expect(student.getByText('Your drop is being prepared')).toBeVisible()
  const trackUrl = student.url()

  // Friends: one joins on the web, three demo friends join by button
  await student.getByRole('link', { name: 'Home' }).click()
  await student.getByRole('button', { name: 'Order with friends' }).click()
  const invite = await student.getByTestId('invite-link').getAttribute('href')
  await desk.getByRole('button', { name: 'Friends join' }).click()
  const friend = await (await browser.newContext({ viewport: { width: 420, height: 900 } })).newPage()
  await friend.goto(invite!)
  await friend.getByLabel('Phone number').fill('9000000000')
  await friend.getByRole('button', { name: 'Get OTP' }).click()
  await friend.getByLabel('OTP').fill('1234')
  await friend.getByRole('button', { name: 'Verify and join' }).click()
  await friend.getByRole('button', { name: /Campus Biryani House/ }).click()
  await friend.getByRole('button', { name: 'Add Chicken Dum Biryani' }).click()
  await friend.getByRole('button', { name: /Add item/ }).click()
  await friend.getByRole('button', { name: /Pay for my food/ }).click()
  await expect(friend.getByText("You're in.")).toBeVisible()
  await expect(student.getByText(/Ordered from/)).toHaveCount(5, { timeout: 20_000 })
  await student.screenshot(shot('05-friends'))

  // Behind the scenes
  await desk.getByRole('button', { name: 'Auto-fill 7 orders' }).click()
  await desk.goto('/ops')
  await expect(desk.getByTestId('ops-order')).toHaveCount(12, { timeout: 20_000 })
  await expect(desk.getByTestId('econ-badge')).toContainText('PASS')
  await desk.screenshot(shot('06-ops-open'))
  await desk.goto('/demo')
  await desk.getByRole('button', { name: 'Close drop now' }).click()
  await desk.goto('/ops')
  await expect(desk.getByTestId('batch').first()).toBeVisible()
  await desk.screenshot(shot('07-ops-batched'))
  const log = await desk.getByTestId('log-row').allInnerTexts()
  expect(log.join(' ')).toContain('update_food_cart')
  expect(log.join(' ')).not.toMatch(/place_food_order|confirm_order|apply_food_coupon/)

  // Delivery and savings
  await student.goto(trackUrl)
  await expect(student.getByText(/with 11 other H12 orders/)).toBeVisible()
  await student.screenshot(shot('08-tracking'))
  await desk.goto('/demo')
  await desk.getByRole('button', { name: '60×' }).click()
  await student.getByRole('link', { name: 'See your savings' }).click({ timeout: 90_000 })
  await expect(student.getByText('₹25', { exact: true })).toBeVisible()
  await student.screenshot(shot('09-savings'))
  expect(errors).toEqual([])
})
